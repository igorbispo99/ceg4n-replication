"""Replay every counterexample that CEG4N accepted (or discarded as spurious) in the Table I runs.
Each one must lie in an input box of the run's radius and must change the top-1 class of the
network quantized with the bits of that iteration (original via onnxruntime, quantized via PyTorch).
With --fixedbv, ESBMC rounds inputs and bounds to 16 fractional bits, so a counterexample may lie
up to one fixed-point step (2**-16) outside the float box."""
import json
import numpy as np
import onnxruntime as ort
import pytest
import torch
from conftest import ROOT, UPSTREAM
from ceg4n.nn import model_provider
from ceg4n.quantization.static import quantization_strategy


def recorded_counterexamples(kind):
    # The committed evidence plus new executions in runs/ (git-ignored), each label once; unfinished runs are skipped.
    runs = {}
    for base in ('evidence/table1', 'evidence/delta04', 'runs'):
        for out in sorted((ROOT/base).glob('t1-*')):
            if (out/'result.json').exists():
                runs.setdefault(out.name, out)
    for history in (h for out in runs.values() for h in sorted(out.glob('upstream-output/history-*/*.json'))):
        h = json.loads(history.read_text())
        run = json.loads((history.parents[2]/'result.json').read_text())
        for i, ce in enumerate(h[kind]):
            yield pytest.param(run, h['bits_sequence'], ce, id=f"{history.parents[2].name}-it{h['iteration']}-{i}")


CASES = list(recorded_counterexamples('valid_counter_examples'))
DISCARDED = list(recorded_counterexamples('invalid_counter_examples'))


def replay(run, bits, ce):
    """Input boxes of the run's radius that contain the point, and the outputs of both networks on it."""
    x = np.asarray(ce['x'], dtype=np.float32)
    tol = 2.0**-16 if run.get('esbmc_encoding') == 'fixedbv' and run['verifier'] == 'ESBMC' else 1e-6
    props = [p for p in json.loads((UPSTREAM/'data/properties'/(run['benchmark']+'.json')).read_text())
             if p['ball_size'] == run['size']]
    inside = [p['id'] for p in props
              if (np.asarray(p['lower_bounds']) - tol <= x).all() and (x <= np.asarray(p['upper_bounds']) + tol).all()]

    session = ort.InferenceSession(str(UPSTREAM/'data/networks'/(run['benchmark']+'.onnx')))
    original = session.run(None, {session.get_inputs()[0].name: x})[0]
    with torch.no_grad():
        quantized = quantization_strategy.quantize(run['benchmark'], bits).model.eval()(torch.from_numpy(x)).numpy()
    return inside, original, quantized


@pytest.mark.skipif(not CASES, reason='no counterexample recorded in runs/ or evidence/')
@pytest.mark.parametrize('run,bits,ce', CASES)
def test_counterexample_is_real(run, bits, ce):
    inside, original, quantized = replay(run, bits, ce)
    assert inside, 'counterexample outside every input box of this radius'
    if original.argmax() == quantized.argmax():
        # A point on a decision boundary of the original network (a tie up to float rounding): PyTorch, which
        # CEG4N uses, and ONNX Runtime break the tie differently. Points next to it, on the side CEG4N saw,
        # are counterexamples, since the quantized network is not near a tie there.
        with torch.no_grad():
            upstream = model_provider(run['benchmark']).model.eval()(torch.from_numpy(np.float32(ce['x']))).numpy()
        best = np.sort(original[0])
        margin = best[-1] - best[-2]
        if upstream.argmax() == quantized.argmax() and margin < 1e-5:
            # Knife-edge point: the original network's two best outputs differ by less than float32 rounding, so on
            # this CPU both runtimes pick the class the quantized network also picks. Seen on a GitHub-hosted runner;
            # the recorded runs saw the other tie-break. The class is hardware-dependent, so the point is neither
            # confirmed nor refuted here (see docs/LIMITATIONS.md, item 6).
            pytest.xfail(f'knife-edge point, class decided by CPU rounding (margin {margin:.2e}): {original} vs {quantized}')
        assert upstream.argmax() != quantized.argmax() and margin < 1e-5, f'top-1 preserved: {original} vs {quantized}'


@pytest.mark.skipif(not DISCARDED, reason='no discarded counterexample recorded in runs/ or evidence/')
@pytest.mark.parametrize('run,bits,ce', DISCARDED)
def test_discarded_counterexample_sits_on_a_decision_boundary(run, bits, ce):
    # CEG4N discards a verifier counterexample whose class does not change when PyTorch evaluates it. Every
    # discarded point lies within 1e-3 of a tie between the two best classes of the original network (with
    # --fixedbv, inputs move in steps of 2**-16, which shifts these outputs by up to about 1e-3), where the class
    # is decided by rounding: for one of them ONNX Runtime breaks the tie the other way.
    inside, original, quantized = replay(run, bits, ce)
    assert inside, 'discarded point outside every input box of this radius'
    with torch.no_grad():
        upstream = model_provider(run['benchmark']).model.eval()(torch.from_numpy(np.float32(ce['x']))).numpy()
    assert upstream.argmax() == quantized.argmax(), 'CEG4N would have accepted this point'
    best = np.sort(original[0])
    assert best[-1] - best[-2] < 1e-3, f'clear class: {original}'
