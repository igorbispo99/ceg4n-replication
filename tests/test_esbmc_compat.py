"""ESBMC 8.5.0 adjustments and the upstream parser on real ESBMC 8.5.0 outputs."""
import json
import numpy as np
import pytest
from conftest import EVIDENCE, FIXTURES
from ceg4n.constants import CMD_TEMPLATE
from ceg4n.verifier.esbmc import ESBMCChecker
from ceg4n_compat import SOLVERS, parse_esbmc_input_values, patch_esbmc_template


def test_patch_drops_only_fixedbv_and_merges_stderr():
    patched = patch_esbmc_template(CMD_TEMPLATE)
    assert '--fixedbv' not in patched
    assert patched.endswith(' 2>&1')
    assert patched.replace(' 2>&1', '') == CMD_TEMPLATE.replace(' --fixedbv', '')
    assert '--interval-analysis' in patched


def test_fixedbv_keeps_the_paper_encoding_without_interval_analysis():
    patched = patch_esbmc_template(CMD_TEMPLATE, 'fixedbv', 'boolector')
    assert '--fixedbv' in patched and '--interval-analysis' not in patched
    assert patched.endswith(' --boolector 2>&1')


def test_unknown_encoding_or_solver_is_rejected():
    with pytest.raises(ValueError):
        patch_esbmc_template(CMD_TEMPLATE, 'intbv')
    with pytest.raises(AssertionError):
        patch_esbmc_template(CMD_TEMPLATE, 'floatbv', 'minisat')


def test_successful_verdict_has_no_counterexample():
    assert ESBMCChecker().get_counter_examples(FIXTURES/'esbmc-8.5.0-successful.txt') is None


def test_violation_trace_is_parsed_into_the_input_vector():
    # Real trace: the iris_3x2 harness with its input box widened to [0, 1]^4 (fixtures/*.c).
    ce = ESBMCChecker().get_counter_examples(FIXTURES/'esbmc-8.5.0-violation.txt')
    np.testing.assert_allclose(ce, [6.498451e-37, 2.716321e-38, 1.793497e-17, 1.979940e-1], rtol=1e-6)
    assert ((0 <= ce) & (ce <= 1)).all()


def test_any_stderr_output_is_treated_as_failure(tmp_path):
    # Why the 2>&1 adjustment is needed: ESBMC 8.5.0 prints its report on stderr.
    err = tmp_path/'err.txt'
    err.write_text('VERIFICATION SUCCESSFUL\n')
    assert ESBMCChecker()._has_errors(err)
    err.write_text('\n')
    assert not ESBMCChecker()._has_errors(err)


def test_replacement_parser_matches_upstream_on_floatbv_traces():
    lines = (FIXTURES/'esbmc-8.5.0-violation.txt').read_text().splitlines()
    np.testing.assert_array_equal(parse_esbmc_input_values(lines), ESBMCChecker()._process_output(lines))


def test_fixedbv_trace_breaks_upstream_parser():
    lines = (FIXTURES/'esbmc-8.5.0-fixedbv-violation.txt').read_text().splitlines()
    with pytest.raises(ValueError):
        ESBMCChecker()._process_output(lines)


def test_fixedbv_trace_one_value_per_input():
    # Real trace: iris_10x2, property 2.01, bits found by the weighted search, fixedbv + Boolector.
    lines = (FIXTURES/'esbmc-8.5.0-fixedbv-violation.txt').read_text().splitlines()
    ce = parse_esbmc_input_values(lines, 'fixedbv')
    assert ce.shape == (4,)
    assert ce[0] == 0.70416259765625 and ce[1] == 0.3248138427734375


def test_fixedbv_layout_is_checked():
    line = 'input[(signed long int)i] = (float)((unsigned int)0.5f)'
    with pytest.raises(AssertionError):
        parse_esbmc_input_values([line] * 3, 'fixedbv')


def test_fixedbv_block_must_repeat_one_value():
    lines = [f'input[(signed long int)i] = (float)((unsigned int){v}f)' for v in (0.5, 0.5, 0.5, 0.25)]
    with pytest.raises(AssertionError):
        parse_esbmc_input_values(lines, 'fixedbv')


@pytest.mark.parametrize('solver', SOLVERS)
def test_every_supported_solver_is_passed_to_esbmc(solver):
    assert patch_esbmc_template(CMD_TEMPLATE, 'fixedbv', solver).endswith(f' --{solver} 2>&1')


def test_parser_reads_signs_exponents_and_casts():
    lines = ['  input[(signed long int)i] = -1.5e-3f (10111010 11000100 10011011 10100110)',
             '  input[(signed long int)i] = 2f',
             '  input[(signed long int)i] = (float)((unsigned int)-0.25f)',
             '  (input + (signed long int)i) = 7.5e+2f',
             '  input = { 0f, 0f, 0f, 0f }',  # initial value, not one of the nondeterministic inputs
             '  x[0][(signed long int)i] = 0.125f']
    np.testing.assert_array_equal(parse_esbmc_input_values(lines), [-1.5e-3, 2.0, -0.25, 750.0])


def test_fixedbv_counterexamples_lie_on_the_16_bit_grid():
    # Why the replay tolerates one step of 2**-16 outside the box for runs with --fixedbv.
    runs = [d for d in EVIDENCE.glob('t1-esbmc-*') if (d/'result.json').exists()
            and json.loads((d/'result.json').read_text()).get('esbmc_encoding') == 'fixedbv']
    xs = [ce['x'] for d in runs for h in d.glob('upstream-output/history-*/*.json')
          for kind in ('valid_counter_examples', 'invalid_counter_examples') for ce in json.loads(h.read_text())[kind]]
    scaled = np.asarray(xs, np.float64) * 2**16
    assert len(xs) >= 20 and (scaled == np.round(scaled)).all()
