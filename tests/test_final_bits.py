"""Independent falsification of the bits that end each Table I run, ours and the paper's.
The witness search lives in scripts/falsify.py; every witness is confirmed with ONNX Runtime."""
import re, signal
import numpy as np
import pytest
import ceg4n.verifier.nnequiv as nnequiv
from conftest import EVIDENCE, PAPER, history, original, properties, quantized, run_onnx, stats
from falsify import box, counterexample, original_classes, refuted, sample
from summarize_table1 import classify
from ceg4n.nn import _ParamProvider
from ceg4n.verifier.base import EquivalenceInstance, EquivalenceSpec, VerifierType
from nnenum.onnx_network import load_onnx_network

SIZES = [0.01, 0.03, 0.05]
# Runs that the paper or this reproduction report as a success (S).
REPRODUCED = [pytest.param(row, id=row['label']) for row in PAPER if classify(stats(row['label']), None) == 'S']
REPORTED = [pytest.param(row, id='paper-' + row['label']) for row in PAPER if row['status'] == 'S']


def prop_2_05(benchmark):
    [prop] = [p for p in properties(benchmark, 0.05) if p['id'] == '2.05']
    return prop


@pytest.mark.parametrize('benchmark', ['iris_4x2', 'iris_10x2', 'iris_15x2'])
def test_only_box_2_05_crosses_a_decision_boundary_of_the_original_network(benchmark):
    for size in SIZES:
        for prop in properties(benchmark, size):
            x = sample(prop, 20000)
            classes = original_classes(benchmark, x)
            label = int(np.argmax(prop['y']))
            assert set(classes) == ({1, 2} if prop['id'] == '2.05' else {label}), prop['id']
    other = sample(prop_2_05(benchmark), 20000)
    other = other[original_classes(benchmark, other) == 2]
    assert len(other) and (original(benchmark, other).argmax(1) == 2).all()


@pytest.mark.parametrize('row', REPRODUCED)
def test_reproduced_successes_are_refuted_only_at_radius_0_05(row):
    bits = stats(row['label'])['bits_sequences'][-1]
    found = refuted(row['model'], bits, float(row['r']))
    assert set(found) == ({'2.05'} if row['r'] == '0.05' else set())
    # Also with the quantized network the verifier read.
    for w in found.values():
        exported = run_onnx(EVIDENCE/row['label']/'quantized'/(row['model'] + '.onnx'), w[None])
        assert original(row['model'], w[None]).argmax() != exported.argmax()


@pytest.mark.parametrize('row', REPORTED)
def test_paper_successes_are_refuted_only_at_radius_0_05(row):
    # With the networks and the quantizer of the artifact (Zenodo v2).
    bits = [int(b) for b in row['bits'].split(',')]
    assert set(refuted(row['model'], bits, float(row['r']))) == ({'2.05'} if row['r'] == '0.05' else set())


def test_report_projection_of_the_counterexample_for_8_7_9():
    # Delta 03: the counterexample found for the paper's bits [8,7,9] lies 1.4e-6 above box 2.05 in its first
    # coordinate (0.74444580078125 = 48788/2**16, a fixed-point value); projected into the box it still changes
    # the class, with quantized outputs 2.9410 and 2.9413.
    [it] = [it for it in history('t1-esbmc-iris_10x2-r005') if it['bits_sequence'] == [8, 7, 9]]
    lo, hi = box(prop_2_05('iris_10x2'))
    x = np.float32(it['valid_counter_examples'][0]['x'][0])
    assert x[0] * 2**16 == 48788 and x[0] - hi[0] == pytest.approx(1.4e-6, abs=1e-7)
    projected = np.clip(x, lo, hi)[None]
    o, q = original('iris_10x2', projected)[0], quantized('iris_10x2', [8, 7, 9], projected)[0]
    assert (o.argmax(), q.argmax()) == (1, 2)
    assert q[1:] == pytest.approx([2.9410, 2.9413], abs=5e-5)


def test_nnequiv_accepts_box_2_05_although_it_holds_a_counterexample(monkeypatch, capsys):
    # iris_4x2, r=0.05, bits [3,3,3], with the networks that run exported. NNEquiv's LP proposes a point that
    # turns out not to change the class; with strategy DONT the region cannot be refined, so
    # StateManager.check prints 'CONTAINS POINT:' and counts the region as equivalent.
    run = EVIDENCE/'t1-nnequiv-iris_4x2-r005'
    monkeypatch.setattr(nnequiv, 'original_model_provider', _ParamProvider(run/'original'))
    monkeypatch.setattr(nnequiv, 'quantized_model_provider', _ParamProvider(run/'quantized'))
    prop = prop_2_05('iris_4x2')
    spec = EquivalenceSpec(spec_id=prop['id'], input_ball_size=prop['ball_size'], input_lower_bounds=prop['lower_bounds'],
                           input_upper_bounds=prop['upper_bounds'], input_shape=prop['input_shape'],
                           x=prop['x'], y=prop['y'], top=1)
    instance = EquivalenceInstance(benchmark='iris_4x2', strategy='DONT', bits_sequence=[3, 3, 3], spec=spec, timeout=60)
    handlers = signal.getsignal(signal.SIGINT), signal.getsignal(signal.SIGTERM)
    try:
        verdict = nnequiv.NNEquivVerifier(VerifierType.NNEQUIV, True).verify_inner(instance)
    finally:  # NNEquiv installs its own SIGINT/SIGTERM handlers
        signal.signal(signal.SIGINT, handlers[0])
        signal.signal(signal.SIGTERM, handlers[1])
    assert verdict is None, 'NNEquiv returned a counterexample'
    assert 'CONTAINS POINT:' in capsys.readouterr().out
    # The witness changes the class also under NNEquiv's own network semantics.
    w = counterexample('iris_4x2', [3, 3, 3], prop)
    nets = [load_onnx_network(str(run/folder/'iris_4x2.onnx')) for folder in ('original', 'quantized')]
    assert nets[0].execute(w).argmax() != nets[1].execute(w).argmax()


@pytest.mark.parametrize('label', ['t1-esbmc-iris_4x2-r005', 't1-nnequiv-iris_4x2-r005',
                                   't1-nnequiv-iris_10x2-r005', 't1-nnequiv-iris_15x2-r005'])
def test_how_each_refuted_run_left_box_2_05_unverified(label):
    log = (EVIDENCE/label/'terminal.log').read_text()
    output = dict(re.findall(r'Verifying property: (\S+)\n(.*?)(?=Verifying property:|\Z)', log, re.S))
    discarded = history(label)[-1]['invalid_counter_examples']
    if label == 't1-nnequiv-iris_4x2-r005':
        # NNEquiv itself accepted the box (previous test); no other Table I run hit that path.
        assert 'CONTAINS POINT:' in output['2.05'] and not discarded
        assert not any('CONTAINS POINT' in (EVIDENCE/row['label']/'terminal.log').read_text()
                       for row in PAPER if row['label'] != label)
    else:
        # The verifier returned a point of box 2.05 that CEG4N judged spurious; upstream then moves on to the
        # next property, so box 2.05 was never verified for the final bits (S* in the summary).
        [ce] = discarded
        lo, hi = box(prop_2_05(history(label)[-1]['benchmark']))
        x = np.float32(ce['x'][0])
        assert ((lo - 2.0**-16 <= x) & (x <= hi + 2.0**-16)).all()
