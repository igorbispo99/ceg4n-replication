"""The greedy bit-width search of delta 04 (scripts/greedy_search.py), checked against the constraint and
cost that upstream's weighted objective (the one NSGA-II optimises) computes for the same bits."""
import json, shutil, subprocess, sys
import pytest
import greedy_search
from conftest import PAPER, ROOT, history, properties
from ceg4n.ceg4n import _profile_model
from ceg4n.optimization.objective import CounterExample, WeightedObjectiveFn
from ceg4n.optimizer import OptimizationInstance, OptimizationType, QuantizationBitsOptimizer

RUNS = [pytest.param(row, id=row['label']) for row in PAPER if row['verifier'] == 'ESBMC']


def points(row, iterations=None):
    """Property centres of the run's radius plus the counterexamples it accepted, as CEG4N collects them."""
    centres = [CounterExample(x=p['x'], y=p['y'], shape=p['input_shape']) for p in properties(row['model'], float(row['r']))]
    found = [CounterExample(x=ce['x'], y=ce['y'], shape=centres[0].shape)
             for it in history(row['label'])[:iterations] for ce in it['valid_counter_examples']]
    return centres + found


def search(benchmark, cexs, optimizer=None):
    optimizer = optimizer or QuantizationBitsOptimizer(OptimizationType.NSGAII, _profile_model(benchmark), 'weighted')
    instance = OptimizationInstance(benchmark=benchmark, params_bounds=(2, 32), counter_examples=cexs, top=1, epsilon=None)
    return greedy_search.optimize(optimizer, instance), optimizer


def upstream_objective(benchmark, cexs):
    return WeightedObjectiveFn(benchmark=benchmark, counter_examples=cexs, neurons_profile=_profile_model(benchmark),
                               history=set(), top=1, epsilon=None)


@pytest.mark.parametrize('row', RUNS)
def test_result_satisfies_the_constraint_of_the_weighted_objective(row):
    cexs = points(row)
    bits, _ = search(row['model'], cexs)
    [cost], [equivalent] = upstream_objective(row['model'], cexs)(bits)
    assert equivalent == 1, f'{bits} changes the class of a collected point'
    # Upstream compares the 0/1 equivalence flag with the number of points, so with more than one point it
    # always adds that number as a penalty: a constant that does not change which bits minimise the cost.
    storage = sum(b * n for b, n in zip(bits, _profile_model(row['model']).values()))
    assert cost == storage + len(cexs)


def test_search_is_deterministic_and_resumes_from_the_previous_bits():
    row = next(r for r in PAPER if r['label'] == 't1-esbmc-iris_10x2-r005')
    first, optimizer = search(row['model'], points(row, iterations=1))
    assert search(row['model'], points(row, iterations=1))[0] == first
    # Next CEG4N iteration: one more counterexample, same optimizer; bits never decrease.
    second, _ = search(row['model'], points(row, iterations=2), optimizer)
    assert all(b >= a for a, b in zip(first, second)) and second != first
    greedy_search.clear_history(optimizer)
    assert search(row['model'], points(row, iterations=2), optimizer)[0] == search(row['model'], points(row, iterations=2))[0]


def test_coarsest_layer_rule_avoids_the_plateau_of_the_first_version(monkeypatch):
    # iris_15x2, r=0.05, all points of the committed run (NSGA-II found no bits for them: QF).
    row = next(r for r in PAPER if r['label'] == 't1-esbmc-iris_15x2-r005')
    monkeypatch.setattr(greedy_search, 'PLATEAU', 'least-bad')
    first, _ = search(row['model'], points(row))
    monkeypatch.setattr(greedy_search, 'PLATEAU', 'coarsest')
    second, _ = search(row['model'], points(row))
    assert greedy_search.UPPER in first, 'the first version climbs a layer to the upper bound'
    assert max(second) < greedy_search.UPPER and sum(second) < sum(first)
    [_], [equivalent] = upstream_objective(row['model'], points(row))(second)
    assert equivalent == 1


def test_search_gives_up_at_the_upper_bound(monkeypatch):
    # The counterexamples of iris_10x2 at r=0.05 need more than 3 bits in some layer.
    monkeypatch.setattr(greedy_search, 'UPPER', 3)
    row = next(r for r in PAPER if r['label'] == 't1-esbmc-iris_10x2-r005')
    bits, optimizer = search(row['model'], points(row))
    assert bits == [] and optimizer.greedy_bits is None


def test_harness_runs_the_greedy_search():
    label = 'pytest-greedy-nnequiv'
    out = ROOT/'runs'/label
    try:
        proc = subprocess.run([sys.executable, str(ROOT/'scripts/run_smoke.py'), '--verifier', 'NNEQUIV', '--benchmark', 'iris_4x2',
                               '--size', '0.01', '--objective', 'weighted', '--search', 'greedy', '--label', label, '--timeout', '300'],
                              capture_output=True, text=True, timeout=400)
        assert proc.returncode == 0, proc.stdout[-2000:]
        result = json.loads((out/'result.json').read_text())
        assert (result['search'], result['seed']) == ('greedy', 7777)
        log = (out/'terminal.log').read_text()
        assert 'Busca greedy: [' in log and 'avaliações' in log
    finally:
        shutil.rmtree(out, ignore_errors=True)
