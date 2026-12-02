"""Delta 05: ESBMC versions and --multi-property. Harness with one assertion per class pair, parser of
several counterexample traces, CEG4N loop that keeps every counterexample of a call, and the committed
comparison (results/delta05-*.csv) checked against the networks."""
import csv, re
import numpy as np
import pytest
import ceg4n.ceg4n as core  # noqa: F401
from conftest import EVIDENCE, FIXTURES, ROOT, original, properties, quantized
from ceg4n.ceg4n import Iteration
from ceg4n.optimization.objective import CounterExample
from ceg4n.verifier.base import VerificationOutput
from ceg4n.verifier.esbmc import ESBMCChecker
from ceg4n_compat import multi_counterexample_loop, pairwise_harness, split_counterexamples
from test_ceg4n_loop import instance

HARNESS = EVIDENCE/'t1-esbmc-iris_4x2-r005/abstractions/esbmc/iris_4x2/main_2_05.c'
VERSIONS = ROOT/'results/delta05-versoes.csv'
CES = ROOT/'results/delta05-contraexemplos.csv'
BISECT = ROOT/'results/delta05-bisseccao.csv'
D05 = ROOT/'evidence/delta05'
RUNS = {m: D05/f't1-esbmc-{m}-r005-v86-pares-mp' for m in ['iris_4x2', 'iris_10x2', 'iris_15x2']}


def fixture(name):
    return (FIXTURES/name).read_text().splitlines()


def test_pairwise_harness_asserts_every_pair_of_distinct_classes():
    src = pairwise_harness(HARNESS.read_text())
    pairs = re.findall(r'__ESBMC_assert\(!\(original_prediction==(\d) && quantized_prediction==(\d)\)', src)
    assert sorted(pairs) == [(str(c), str(d)) for c in range(3) for d in range(3) if c != d]
    assert 'property_holds = (original_prediction==quantized_prediction)' not in src
    # Their conjunction is the upstream property: equal top-1 classes.
    for o in range(3):
        for q in range(3):
            assert all(not (o == int(c) and q == int(d)) for c, d in pairs) == (o == q)
    # Everything else (box, networks, top-1) is the upstream harness, and the message upstream looks for is kept.
    assert src.split('static inline void check_top')[0] == HARNESS.read_text().split('static inline void check_top')[0]
    assert src.count('Networks not equivalent.') == 7  # 6 assertions + check_epsilon


def test_pairwise_harness_rejects_an_unknown_layout():
    with pytest.raises(AssertionError):
        pairwise_harness('int main() {}')


def test_esbmc_6_10_trace_prints_each_input_once():
    [(claim, x)] = split_counterexamples(fixture('esbmc-6.10.0-artigo-violation.txt'))
    assert claim == 'Networks not equivalent.'
    assert x == [0.73931884765625, 0.2932891845703125, 0.692413330078125, 0.56402587890625]
    # Upstream's parser (written for the ESBMC of 2022) reads the same values.
    assert ESBMCChecker()._process_output(fixture('esbmc-6.10.0-artigo-violation.txt')).tolist() == x


def test_multi_property_returns_one_trace_per_violated_pair():
    found = split_counterexamples(fixture('esbmc-8.6.0-pares-multi-property.txt'))
    assert [c for c, _ in found] == ['Networks not equivalent. (1->2)', 'Networks not equivalent. (2->1)']
    assert all(len(x) == 4 for _, x in found)
    # Both points lie in the box of property 2.05.
    [prop] = [p for p in properties('iris_4x2', 0.05) if p['id'] == '2.05']
    for _, x in found:
        assert np.all(np.float32(prop['lower_bounds'][0]) <= np.float32(x))
        assert np.all(np.float32(x) <= np.float32(prop['upper_bounds'][0]))


def test_upstream_parser_concatenates_the_traces_of_multi_property():
    # Without the delta 05 loop, CEG4N would reshape 8 values into the (1, 4) input and crash.
    from ceg4n_compat import parse_esbmc_input_values
    values = parse_esbmc_input_values(fixture('esbmc-8.6.0-pares-multi-property.txt'), 'fixedbv')
    assert values.size == 8
    with pytest.raises(ValueError):
        np.reshape(values, [1, 4])


def test_upstream_harness_has_a_single_top1_claim():
    # Why --multi-property alone cannot return more than one counterexample per call: main() reaches
    # one assertion (check_top for top-1; check_epsilon is the other branch).
    src = HARNESS.read_text()
    assert src.count('__ESBMC_assert(') == 2
    assert re.search(r'#define EQUIVALENCE 0\b', src) and 'if(EQUIVALENCE == 0)' in src


class ListVerifier:
    def __init__(self, outputs):
        self.outputs, self.calls = list(outputs), []

    def verify(self, inst):
        self.calls.append(inst.spec.spec_id)
        return self.outputs.pop(0) if self.outputs else VerificationOutput(None, None, None)


@pytest.mark.parametrize('outputs,valid,invalid,calls', [
    ([[[0.25] * 4, [0.75] * 4]], 1, 1, 1),            # a valid point among the traces stops at this property
    ([[[0.25] * 4, [0.3] * 4]], 0, 2, 3),             # all spurious: the property counts as verified (S*)
    ([None, [[0.6] * 4, [0.7] * 4, [0.1] * 4]], 2, 1, 2),
], ids=['valid-among-spurious', 'all-spurious', 'second-property'])
def test_loop_keeps_every_counterexample_of_a_call(monkeypatch, outputs, valid, invalid, calls):
    monkeypatch.setattr(Iteration, '_is_valid', lambda self, ce: ce.x[0][0] >= 0.5)
    verifier = ListVerifier([VerificationOutput(o and [np.array(x) for x in o], None, None) for o in outputs])
    it = Iteration.__new__(Iteration)
    it._verifier = verifier
    loop = multi_counterexample_loop(CounterExample)
    insts = [instance()] * 3
    (v, i), bits, failure = loop(it, insts, [3, 3, 3])
    assert (len(v), len(i), len(verifier.calls), failure) == (valid, invalid, calls, 0)


@pytest.mark.skipif(not VERSIONS.exists(), reason='delta 05 comparison not generated')
def test_artifact_command_crashes_on_8_x_and_runs_on_6_10_and_7_0():
    rows = list(csv.DictReader(VERSIONS.open()))
    by = lambda config: {r['veredito'] for r in rows if r['config'] == config}
    assert by('8.5-artigo') == by('8.6-artigo') == {'ERRO'}
    assert 'ERRO' not in by('6.10-artigo') | by('7.0-artigo')


@pytest.mark.skipif(not CES.exists(), reason='delta 05 comparison not generated')
def test_committed_counterexamples_replay_on_the_networks():
    rows = list(csv.DictReader(CES.open()))
    assert rows
    for r in rows:
        model, rest = r['case'].split('-r0')
        bits = [int(b) for b in r['case'].split('-b')[1].split('_')]
        x = np.float32(r['x'].split())[None]
        o, q = original(model, x)[0].argmax(), quantized(model, bits, x)[0].argmax()
        assert (int(r['original']), int(r['quantizada'])) == (o, q), r
        assert (r['genuino'] == 'True') == (o != q)
        [prop] = [p for p in properties(model, float('0.' + rest[:2])) if p['id'] == r['prop']]
        # With --fixedbv the box bounds are rounded to the fixed-point grid (16 fractional bits), so a point may
        # fall outside the float box by less than one step (one case, 1.4e-6 above an upper bound).
        step = 2.0 ** -16
        assert np.all(np.float32(prop['lower_bounds'][0]) - step <= x[0]) and np.all(x[0] <= np.float32(prop['upper_bounds'][0]) + step)


@pytest.mark.skipif(not VERSIONS.exists(), reason='delta 05 comparison not generated')
def test_multi_property_with_one_claim_returns_the_same_point():
    # The upstream harness has one assertion, so --multi-property cannot add a counterexample.
    rows = list(csv.DictReader(VERSIONS.open()))
    ces = list(csv.DictReader(CES.open()))
    point = lambda r, config: [c['x'] for c in ces if (c['case'], c['prop'], c['config']) == (r['case'], r['prop'], config)]
    pairs = 0
    for r in rows:
        if r['config'] == '8.6-d03' and r['veredito'] == 'FALHA':
            mp = [m for m in rows if (m['case'], m['prop'], m['config']) == (r['case'], r['prop'], '8.6-d03-mp')]
            if mp and mp[0]['veredito'] == 'FALHA':
                mp = mp[0]
                assert point(r, '8.6-d03') == point(mp, '8.6-d03-mp') and len(point(r, '8.6-d03')) == 1
                pairs += 1
    assert pairs >= 2


@pytest.mark.skipif(not VERSIONS.exists(), reason='delta 05 comparison not generated')
def test_small_radii_are_proved_by_every_working_configuration():
    rows = list(csv.DictReader(VERSIONS.open()))
    small = [r for r in rows if float(r['r']) < 0.05 and r['config'] not in ('8.5-artigo', '8.6-artigo')]
    assert small and {r['veredito'] for r in small} == {'SUCESSO'}


@pytest.mark.skipif(not BISECT.exists(), reason='delta 05 bisection not generated')
def test_bisection_of_the_artifact_command():
    rows = {(r['versao'], r['opcoes']): r for r in csv.DictReader(BISECT.open())}
    for v in ['6.10', '7.0', '7.4', '7.11', '8.0']:
        assert rows[(v, 'artefato')]['resultado'] == 'SUCESSO' and rows[(v, 'artefato')]['solver'].startswith('Boolector')
    for v in ['8.3', '8.4']:
        # Default solver changed to Bitwuzla, which exhausts the 4 GiB cap; --boolector restores the command.
        assert (rows[(v, 'artefato')]['resultado'], rows[(v, 'artefato')]['padrao']) == ('MEM', 'True')
        assert rows[(v, 'artefato')]['solver'].startswith('Bitwuzla')
        assert rows[(v, 'artefato+boolector')]['resultado'] == 'SUCESSO'
    for v in ['8.5', '8.6']:
        assert {rows[(v, o)]['resultado'] for o in ('artefato', 'artefato+boolector')} == {'ERRO (irep2_cast_error)'}


def _stats(run):
    import json
    return json.loads(next(run.glob('upstream-output/stats-*/*.json')).read_text())


@pytest.mark.skipif(not all(r.exists() for r in RUNS.values()), reason='delta 05 CEG4N runs not archived')
def test_ceg4n_runs_with_pairs_and_multi_property():
    from summarize_table1 import classify
    import json
    states = {m: classify(_stats(run), json.loads((run/'result.json').read_text())) for m, run in RUNS.items()}
    assert states == {'iris_4x2': 'QF', 'iris_10x2': 'TO', 'iris_15x2': 'TO'}
    for run in RUNS.values():
        assert '--multi-property' in (run/'terminal.log').read_text().split('Ajuste de compatibilidade ESBMC')[1].splitlines()[0]
        hist = [json.loads(h.read_text()) for h in run.glob('upstream-output/history-*/*.json')]
        assert sum(len(h['invalid_counter_examples']) for h in hist) == 0


@pytest.mark.skipif(not all(r.exists() for r in RUNS.values()), reason='delta 05 CEG4N runs not archived')
@pytest.mark.parametrize('model,bits', [('iris_10x2', [4, 2, 4]), ('iris_15x2', [4, 3, 2])])
def test_timeout_discarded_a_genuine_counterexample(model, bits):
    # ESBMC printed a violation of (1->2) before the 20-minute limit of each ESBMC call hit the last claim; CEG4N kept only the TO.
    assert _stats(RUNS[model])['bits_sequences'][-1] == bits and _stats(RUNS[model])['failure'] == 1
    out = (RUNS[model]/f'abstractions/esbmc/{model}/main_2_05.c-output.txt').read_text().splitlines()
    assert 'VERIFICATION' not in ' '.join(out[-5:])
    [(claim, x)] = split_counterexamples(out)
    assert claim == 'Networks not equivalent. (1->2)'
    x = np.float32(x)[None]
    assert (original(model, x)[0].argmax(), quantized(model, bits, x)[0].argmax()) == (1, 2)


@pytest.mark.skipif(not RUNS['iris_4x2'].exists(), reason='delta 05 CEG4N runs not archived')
def test_qf_of_iris_4x2_is_a_search_failure():
    import json
    xs = [np.float32(c['x']).reshape(1, -1) for h in RUNS['iris_4x2'].glob('upstream-output/history-*/*.json')
          for c in json.loads(h.read_text())['valid_counter_examples']]
    x = np.concatenate(xs)
    assert len(x) == 7
    assert (quantized('iris_4x2', [14, 14, 14], x).argmax(1) == original('iris_4x2', x).argmax(1)).all()


@pytest.mark.skipif(not CES.exists(), reason='delta 05 comparison not generated')
def test_spurious_counterexamples_are_within_the_fixed_point_error():
    # ESBMC computes the C program in fixed point (--fixedbv); its outputs differ from float32 by a few 1e-4,
    # more than the margin of the original network at every spurious point.
    rows = list(csv.DictReader(CES.open()))
    spurious = [r for r in rows if r['genuino'] == 'False']
    assert spurious
    for r in rows:
        assert r['esbmc_original'] != r['esbmc_quantizada'], r  # the C program violates the property
    for r in spurious:
        assert float(r['margem_original']) < 5e-4, r
        if r['dif_original']:
            assert max(float(r['dif_original']), float(r['dif_quantizada'])) > float(r['margem_original']) / 2, r
            assert max(float(r['dif_original']), float(r['dif_quantizada'])) < 1e-3, r


def test_trace_classes_reads_the_fixed_point_outputs_of_both_networks():
    from ceg4n_compat import trace_classes
    lines = ['  Y[(signed long int)r][0] = (float [3])((float)((unsigned int)-5.98f))'] * 4 + [
        '  Y[(signed long int)r][1] = (float [3])((float)((unsigned int)3.8299f))',
        '  Y[(signed long int)r][2] = (float [3])((float)((unsigned int)3.8298f))',
        '  Y[(signed long int)r][0] = -5.99f (11111111 11111010 00000110 00100100)',
        '  Y[(signed long int)r][1] = 3.828f (00000000 00000011 11010011 11111000)',
        '  Y[(signed long int)r][2] = 3.8281f (00000000 00000011 11010100 00000011)',
        '  original_prediction = 1 (00000000 00000000 00000000 00000001)',
        '  quantized_prediction = 2 (00000000 00000000 00000000 00000010)', 'Violated property:']
    [t] = trace_classes(lines)
    assert (t['original'], t['quantized']) == (1, 2)
    assert t['outputs'] == [[-5.98, 3.8299, 3.8298], [-5.99, 3.828, 3.8281]]
