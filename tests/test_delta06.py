"""Delta 06: several ESBMC witnesses per property, with the neighborhoods of spurious witnesses excluded."""
import json
import re

import numpy as np
import pytest

from conftest import ROOT
from ceg4n.ceg4n import Iteration
from ceg4n.optimization.objective import CounterExample
from ceg4n.verifier.base import VerificationOutput
from ceg4n_compat import exclusion_harness, search_near, witness_loop
from test_ceg4n_loop import instance

HARNESS = ROOT/'evidence/delta05/harness/iris_4x2-r005-b12_10_10/main_2_05.c'
SPURIOUS = [0.695632935, 0.283355713, 0.670791626, 0.578338623]  # 8.6.0 on this harness (delta05-contraexemplos.csv)
_ASSUME = re.compile(r'__ESBMC_assume\(!\((.*)\)\);')
_BOUND = re.compile(r'x\[0\]\[(\d)\] (>=|<=) (-?[\d.e+-]+)f')


def excluded_by(src, x):
    """Evaluate the exclusions of a harness at x, as ESBMC would (True: x is removed from the box)."""
    out = []
    for body in _ASSUME.findall(src):
        ok = True
        for w, op, v in _BOUND.findall(body):
            ok &= (x[int(w)] >= float(v)) if op == '>=' else (x[int(w)] <= float(v))
        out.append(ok)
    return any(out)


def test_exclusion_harness_without_points_is_the_upstream_harness():
    assert exclusion_harness(HARNESS.read_text(), [], 2 ** -10) == HARNESS.read_text()


def test_exclusion_harness_removes_the_ball_of_each_point_and_nothing_else():
    radius = 2 ** -10
    other = [0.73, 0.33, 0.68, 0.58]
    src = exclusion_harness(HARNESS.read_text(), [np.float32(SPURIOUS), np.float32(other)], radius)
    assert src.count('__ESBMC_assume(!(') == 2
    # Inserted right after the box assumptions, before the networks are called.
    head, tail = src.split('add_input_assumptions(input, x);\n', 1)[1].split('original(x, original_output);')
    assert head.count('__ESBMC_assume(!(') == 2
    for p in (SPURIOUS, other):
        assert excluded_by(src, np.float32(p))
        assert excluded_by(src, np.float32(p) + np.float32(radius * 0.99))
        assert not excluded_by(src, np.float32(p) + np.float32([radius * 1.01, 0, 0, 0]))
    # The rest of the program is untouched.
    assert re.sub(r'    // delta 06.*\n(    __ESBMC_assume\(!\(.*\n)+', '', src) == HARNESS.read_text()


def test_exclusion_harness_rejects_an_unknown_layout():
    with pytest.raises(AssertionError):
        exclusion_harness('int main() {}', [[0.0] * 4], 0.1)


def boundaries(original_at, quantized_at):
    """Synthetic networks whose top-1 class switches from 0 to 1 when x[0] crosses a threshold."""
    return lambda x: ((np.asarray(x)[:, 0] >= original_at).astype(int), (np.asarray(x)[:, 0] >= quantized_at).astype(int))


def test_search_near_finds_the_strip_between_the_two_boundaries():
    lo, hi = np.zeros(4, np.float32), np.ones(4, np.float32)
    p = np.float32([0.4999, 0.5, 0.5, 0.5])          # same class in both networks: a spurious witness
    w = search_near(p, lo, hi, 1e-3, boundaries(0.5, 0.50001), n=16)
    assert w is not None and 0.5 <= w[0] < 0.50001
    assert np.all(np.abs(w - p) <= 1e-3 + 1e-7) and np.all((lo <= w) & (w <= hi))


def test_search_near_returns_none_when_the_networks_agree_in_the_ball():
    lo, hi = np.zeros(4, np.float32), np.ones(4, np.float32)
    assert search_near(np.float32([0.4999, .5, .5, .5]), lo, hi, 1e-3, boundaries(0.5, 0.5), n=64) is None
    # A disagreement outside the ball is not reached.
    assert search_near(np.float32([0.4, .5, .5, .5]), lo, hi, 1e-3, boundaries(0.5, 0.6), n=64) is None


class ScriptedVerifier:
    """Returns one scripted output per call and records the exclusions in force at each call."""
    def __init__(self, outputs, store):
        self.outputs, self.store, self.calls = list(outputs), store, []

    def verify(self, inst):
        self.calls.append((inst.spec.spec_id, len(self.store.get(inst.spec.spec_id, []))))
        out = self.outputs.pop(0) if self.outputs else None
        if isinstance(out, VerificationOutput):
            return out
        return VerificationOutput(out and [np.array(x) for x in out], None, None)


def run_loop(monkeypatch, outputs, witnesses=4, search=None, props=2):
    monkeypatch.setattr(Iteration, '_is_valid', lambda self, ce: ce.x[0][0] >= 0.5)
    store, lines = {}, []
    verifier = ScriptedVerifier(outputs, store)
    it = Iteration.__new__(Iteration)
    it._verifier = verifier
    loop = witness_loop(CounterExample, witnesses, 2 ** -10, store, search=search,
                        log=lambda line, flush=True: lines.append(json.loads(line[4:])))
    (valid, invalid), bits, failure = loop(it, [instance()] * props, [3, 3, 3])
    return valid, invalid, failure, verifier.calls, lines, store


def test_spurious_witnesses_are_excluded_until_a_genuine_one(monkeypatch):
    valid, invalid, failure, calls, lines, store = run_loop(monkeypatch, [[[0.2] * 4], [[0.3] * 4], [[0.7] * 4]])
    assert (len(valid), len(invalid), failure) == (1, 2, 0)
    assert [n for _, n in calls] == [0, 1, 2]          # each call sees the spurious witnesses before it
    assert lines[-1] == dict(prop=instance().spec.spec_id, evento='propriedade', resultado='contraexemplo', chamadas=3, excluidas=2)
    assert store == {}


def test_the_cap_makes_the_property_inconclusive_and_the_run_goes_on(monkeypatch):
    valid, invalid, failure, calls, lines, _ = run_loop(monkeypatch, [[[0.2] * 4]] * 3 + [None], witnesses=3)
    assert (len(valid), len(invalid), failure) == (0, 3, 0)
    assert len(calls) == 4                              # 3 on the first property, 1 on the second
    results = [l['resultado'] for l in lines if l['evento'] == 'propriedade']
    assert results == ['inconclusiva', 'verificada']


def test_success_after_exclusions_is_reported_apart(monkeypatch):
    *_, lines, _ = run_loop(monkeypatch, [[[0.2] * 4], None, None], props=1)
    assert [l['resultado'] for l in lines if l['evento'] == 'propriedade'] == ['verificada_fora_das_exclusoes']


def test_one_witness_reproduces_the_upstream_loop(monkeypatch):
    # witnesses=1: a spurious counterexample sends the loop to the next property, as upstream does.
    valid, invalid, failure, calls, *_ = run_loop(monkeypatch, [[[0.2] * 4], [[0.8] * 4]], witnesses=1)
    assert (len(valid), len(invalid), failure, len(calls)) == (1, 1, 0, 2)


def test_timeout_and_failure_stop_the_run(monkeypatch):
    out = run_loop(monkeypatch, [[[0.2] * 4], VerificationOutput(None, TimeoutError(), None)])
    assert out[2] == 1 and out[0] == []
    out = run_loop(monkeypatch, [VerificationOutput(None, None, RuntimeError())])
    assert out[2] == 2


def test_a_point_found_near_a_spurious_witness_is_replayed_and_kept(monkeypatch):
    found = lambda self, point, spec: np.float32([0.6, 0.1, 0.1, 0.1])
    valid, invalid, failure, calls, lines, _ = run_loop(monkeypatch, [[[0.2] * 4]], search=found)
    assert (len(valid), len(invalid), len(calls)) == (1, 1, 1)
    assert [l['genuina'] for l in lines if l['evento'] == 'busca'] == [True]
    # A point the replay rejects is not kept, and the witness is excluded as usual.
    rejected = lambda self, point, spec: np.float32([0.1, 0.1, 0.1, 0.1])
    valid, invalid, failure, calls, lines, _ = run_loop(monkeypatch, [[[0.2] * 4], [[0.9] * 4]], search=rejected)
    assert (len(valid), [n for _, n in calls]) == (1, [0, 1])


# ---- recorded results (results/delta06-*.csv) ----
import csv
from falsify import original, properties, quantized

BOXES = ROOT/'results/delta06-caixas.csv'
POINTS = ROOT/'results/delta06-caixas-pontos.csv'
RUNS = ROOT/'results/delta06-execucoes.csv'
RADIUS = 2.0 ** -10


def _rows(path):
    return list(csv.DictReader(path.open()))


@pytest.mark.skipif(not POINTS.exists(), reason='delta 06 boundary boxes not summarized')
def test_points_of_the_boundary_boxes_replay_and_respect_the_exclusions():
    rows = _rows(POINTS)
    assert rows
    for r in rows:
        model = r['caso'].split('-r0')[0]
        bits = [int(b) for b in r['caso'].split('-b')[1].split('_')]
        x = np.float32(r['x'].split())
        o, q = original(model, x[None])[0].argmax(), quantized(model, bits, x[None])[0].argmax()
        assert (r['genuino'] == 'True') == (o != q), r
        [prop] = [p for p in properties(model, 0.05) if p['id'] == '2.05']
        lo, hi = np.float32(prop['lower_bounds'][0]), np.float32(prop['upper_bounds'][0])
        step = 2.0 ** -16  # witnesses: box bounds rounded to the fixed-point grid, as in delta 05
        assert np.all(lo - step <= x) and np.all(x <= hi + step), r
        same = [p for p in rows if (p['caso'], p['versao'], p['modo']) == (r['caso'], r['versao'], r['modo'])
                and p['evento'] == 'testemunha']
        if r['evento'] == 'busca':
            # the float32 search stays in the box and in the ball of the witness it started from
            [seed] = [np.float32(p['x'].split()) for p in same if p['k'] == r['k']]
            assert np.all(lo <= x) and np.all(x <= hi)
            assert np.abs(x - seed).max() <= RADIUS
        else:
            # ESBMC never returned a point inside the ball of an earlier (spurious) witness of the same loop
            for p in same:
                if int(p['k']) < int(r['k']):
                    c = np.float32(p['x'].split())
                    assert not np.all((np.float32(c - RADIUS) <= x) & (x <= np.float32(c + RADIUS))), (r, p)


@pytest.mark.skipif(not BOXES.exists(), reason='delta 06 boundary boxes not summarized')
def test_loop_outcomes_on_the_boundary_boxes():
    rows = {(r['caso'], r['versao'], r['modo']): r for r in _rows(BOXES)}
    spurious = ['iris_4x2-r005-b11_14_14', 'iris_4x2-r005-b12_10_10']
    for case in spurious:
        for v in ('8.6', '6.10'):
            w8, w8b = rows[(case, v, 'w8')], rows[(case, v, 'w8b')]
            # the first witness is spurious in every loop: upstream would have counted the property as verified
            assert int(w8['espurias']) >= 1 and int(w8b['espurias']) == 1
            # with the float32 search the first call is enough
            assert (w8b['resultado'], w8b['chamadas'], w8b['busca_achou']) == ('contraexemplo', '1', '1')
            # without it ESBMC needs several calls, or runs out of them
            assert int(w8['chamadas']) >= 4
            assert w8['resultado'] == 'contraexemplo' or (w8['resultado'], w8['chamadas']) == ('inconclusiva', '8')
    assert not any(r['resultado'].startswith('verificada') for r in rows.values())


@pytest.mark.skipif(not RUNS.exists(), reason='delta 06 CEG4N runs not summarized')
def test_the_loop_does_not_change_runs_without_spurious_witnesses():
    rows = _rows(RUNS)
    by = {}
    for r in rows:
        if r['espurias'] == '0':
            by.setdefault((r['rede'], r['versao']), set()).add((r['status'], r['bits_ultimos'], r['iteracoes'], r['testemunhas']))
    assert by
    assert all(len(v) == 1 for v in by.values()), by
