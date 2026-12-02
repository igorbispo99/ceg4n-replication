"""Status mapping used to compare the runs with Table I of the paper."""
import pytest
from summarize_table1 import classify, iterations


def stats(bits=(3, 3, 3), failure=0, iteration=0):
    return {'bits_sequences': [list(bits)], 'failure': failure, 'iteration': iteration}


@pytest.mark.parametrize('s,expected', [
    (stats(), 'S'), (stats(failure=1), 'TO'), (stats(failure=2), 'VF'), (stats(bits=()), 'QF')])
def test_paper_statuses(s, expected):
    assert classify(s, {'exit_code': 0}) == expected


def test_runs_without_upstream_stats():
    assert classify(None, {'exit_code': 124}) == 'TO-ext'
    assert classify(None, {'exit_code': 1}) == 'erro(1)'
    assert classify(None, None) is None


def test_delta04_metrics_of_a_committed_run():
    import summarize_delta04
    row = {'model': 'iris_4x2', 'verifier': 'ESBMC', 'r': '0.05'}
    d = summarize_delta04.describe(row, '')
    assert (d['status'], d['iter'], d['first_bits'], d['bits']) == ('S*', 10, '3,3,3', '11,14,14')
    # Layers of 4x4+4, 4x4+4 and 3x4+3 parameters, against 32-bit floats.
    assert (d['storage'], d['ratio']) == (11 * 20 + 14 * 20 + 14 * 15, round(710 / (32 * 55), 3))
    assert d['refuted'] == '2.05' and d['ces'] == 9
    assert summarize_delta04.describe(row, '-no-such-run') is None


def test_iterations_are_counted_from_one():
    assert iterations(stats(iteration=0)) == 1
    assert iterations(stats(iteration=10)) == 11
    assert iterations(None) is None
