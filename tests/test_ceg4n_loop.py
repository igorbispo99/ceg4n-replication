"""The upstream CEG4N loop (ExperimentRunner) driven by a scripted optimizer and verifier, so that the statuses
of summarize_table1 are checked on the files upstream really writes, plus two upstream behaviours that matter
for reading Table I."""
import numpy as np
import pytest
import summarize_table1
import ceg4n.ceg4n as core
from conftest import properties
from ceg4n.ceg4n import ExperimentRunner, Iteration, RunInstance
from ceg4n.optimization.objective import CounterExample
from ceg4n.verifier.base import EquivalenceInstance, EquivalenceSpec, VerificationOutput, Verifier, VerifierType

# Points returned by the scripted verifier; Iteration._is_valid is replaced by "first coordinate >= 0.5".
VALID, OTHER_VALID, SPURIOUS = [0.5] * 4, [0.75] * 4, [0.25] * 4
PROVEN, TIMEOUT, FAILURE = (VerificationOutput(None, None, None), VerificationOutput(None, TimeoutError(), None),
                            VerificationOutput(None, None, RuntimeError('verifier failure')))


def found(x):
    return VerificationOutput(np.array(x), None, None)


class ScriptedOptimizer:
    optimiation_type = 'nsgaii'  # (sic) upstream name

    def __init__(self, bits):
        self.bits = list(bits)

    def clear_history(self):
        pass

    def optimize(self, instance):
        return self.bits.pop(0)


class ScriptedVerifier:
    verifier_type = VerifierType.NNEQUIV

    def __init__(self, outputs):
        self.outputs, self.calls = list(outputs), []

    def verify(self, instance):
        self.calls.append(instance.spec.spec_id)
        return self.outputs.pop(0) if self.outputs else PROVEN


@pytest.mark.parametrize('bits,outputs,status,iterations,discarded,calls', [
    ([[3, 3, 3]], [], 'S', 1, 0, ['1.01', '2.01', '3.01']),
    ([[3, 3, 3], [4, 4, 4]], [PROVEN, found(VALID)], 'S', 2, 0, ['1.01', '2.01', '1.01', '2.01', '3.01']),
    # A spurious point is discarded and the next property is verified; that property stays unproven (S*).
    ([[3, 3, 3]], [found(SPURIOUS)], 'S', 1, 1, ['1.01', '2.01', '3.01']),
    ([[3, 3, 3]], [PROVEN, TIMEOUT], 'TO', 1, 0, ['1.01', '2.01']),
    ([[3, 3, 3], [4, 4, 4]], [found(VALID), TIMEOUT], 'TO', 2, 0, ['1.01', '1.01']),
    ([[3, 3, 3]], [FAILURE], 'VF', 1, 0, ['1.01']),
    ([[]], [], 'QF', 1, 0, []),
    ([[3, 3, 3], [4, 4, 4], []], [found(VALID), found(OTHER_VALID)], 'QF', 3, 0, ['1.01', '1.01']),
], ids=['S', 'S-after-refinement', 'S*', 'TO', 'TO-after-refinement', 'VF', 'QF', 'QF-after-refinement'])
def test_statuses_from_upstream_output(tmp_path, monkeypatch, bits, outputs, status, iterations, discarded, calls):
    monkeypatch.setattr(core, 'OUTPUT_FOLDER', tmp_path/'upstream-output')
    monkeypatch.setattr(core, 'original_model_provider', core.model_provider)  # read by the final statistics
    monkeypatch.setattr(Iteration, '_is_valid', lambda self, ce: ce.x[0][0] >= 0.5)
    verifier = ScriptedVerifier(outputs)
    run = RunInstance(benchmark='iris_4x2', strategy='DONT', properties=properties('iris_4x2', 0.01),
                      objective='weighted', ball_size=0.01, top=1, epsilon=None)
    ExperimentRunner(ScriptedOptimizer(bits), verifier).run(run)

    monkeypatch.setattr(summarize_table1, 'run_dir', lambda label: tmp_path)
    _, stats = summarize_table1.load_run('scripted')
    assert summarize_table1.classify(stats, None) == status
    assert summarize_table1.iterations(stats) == iterations
    assert summarize_table1.discarded_in_last_iteration('scripted', stats) == discarded
    assert stats['bits_sequences'] == [bits[-1]]
    assert verifier.calls == calls


def instance(benchmark='iris_4x2'):
    p = properties(benchmark, 0.01)[0]
    spec = EquivalenceSpec(spec_id=p['id'], input_ball_size=p['ball_size'], input_lower_bounds=p['lower_bounds'],
                           input_upper_bounds=p['upper_bounds'], input_shape=p['input_shape'], x=p['x'], y=p['y'], top=1)
    return EquivalenceInstance(benchmark=benchmark, strategy='DONT', bits_sequence=[3, 3, 3], spec=spec, timeout=60)


def test_verifier_errors_abort_the_run_instead_of_reporting_vf():
    # Verifier.verify re-raises before recording the failure, so this artifact never writes failure=2:
    # a crashing verifier ends the process (erro(1) in the summary), unlike the VF of the paper.
    class Crashing(Verifier):
        def prepare_benchmarks(self, equivalence_instance):
            pass

        def verify_inner(self, equivalence_instance):
            raise RuntimeError('Verification failed with errors.')

    with pytest.raises(RuntimeError):
        Crashing(VerifierType.ESBMC).verify(instance())


def test_epsilon_equivalence_never_accepts_a_counterexample(monkeypatch):
    # Known upstream defect, relevant for ACAS Xu: the epsilon branch of Iteration._is_valid returns nothing,
    # so every counterexample would be discarded as spurious. Outputs here differ by 1.0 > epsilon = 0.05.
    monkeypatch.setattr(core, '_make_prediction', lambda run, x, dtype: (np.array([[0., 1., 0.]]), np.array([[1., 0., 0.]])))
    ce = CounterExample(x=[[0.] * 4], y=1, shape=[1, 4])
    is_valid = lambda top, epsilon: Iteration(0, [], [], RunInstance('iris_4x2', 'DONT', [], 'weighted', 0.01, top, epsilon),
                                              None, None)._is_valid(ce)
    assert is_valid(top=1, epsilon=None)
    assert is_valid(top=None, epsilon=0.05) is None
