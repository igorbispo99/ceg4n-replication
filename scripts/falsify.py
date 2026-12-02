"""Independent search for counterexamples to the top-1 equivalence of a quantized network.

A counterexample is searched for in an input box, first by sampling and, when the box holds two classes of
the original network, by bisecting a segment that crosses the decision boundary, once for each network:
a point between the two crossings is classified differently. Not finding one proves nothing; finding one
refutes a success reported for those bits. Witnesses are confirmed with ONNX Runtime on the original
network of the artifact and PyTorch on the network built by the artifact's quantizer.
Upstream resolves data/ relative to the working directory, so importing this module moves into it."""
import functools, json, os, pathlib, sys

root = pathlib.Path(__file__).resolve().parents[1]
upstream = root/'vendor/ceg4n-experiments'
os.chdir(upstream/'ceg4n')
sys.path[:0] = [str(upstream/q) for q in ['ceg4n/src', 'libs/nnenum/src', 'libs/nnequiv/src']]

import numpy as np
import onnxruntime as ort
import torch
from ceg4n.nn import model_provider
from ceg4n.quantization.static import quantization_strategy


def properties(benchmark, size=None):
    props = json.loads((upstream/'data/properties'/(benchmark + '.json')).read_text())
    return [p for p in props if size is None or p['ball_size'] == size]


@functools.lru_cache(maxsize=None)
def _session(path):
    return ort.InferenceSession(path)


def run_onnx(path, x):
    # The networks of the artifact and the ones exported by CEG4N take a batch of exactly one input.
    session = _session(str(path))
    name = session.get_inputs()[0].name
    return np.concatenate([session.run(None, {name: row[None]})[0] for row in np.asarray(x, np.float32)])


def original(benchmark, x):
    """Original network of the artifact, evaluated by ONNX Runtime."""
    return run_onnx(upstream/'data/networks'/(benchmark + '.onnx'), x)


@functools.lru_cache(maxsize=None)
def _original_model(benchmark):
    return model_provider(benchmark).model.eval()


@functools.lru_cache(maxsize=None)
def _quantized_model(benchmark, bits):
    return quantization_strategy.quantize(benchmark, list(bits)).model.eval()


def original_classes(benchmark, x):
    # PyTorch copy of the original network, used only to search quickly.
    with torch.no_grad():
        return _original_model(benchmark)(torch.from_numpy(np.atleast_2d(x))).numpy().argmax(1)


def quantized(benchmark, bits, x):
    """Network quantized by the artifact's own quantizer, evaluated by PyTorch."""
    with torch.no_grad():
        return _quantized_model(benchmark, tuple(bits))(torch.from_numpy(np.asarray(x, np.float32))).numpy()


def box(prop):
    return np.float32(prop['lower_bounds'][0]), np.float32(prop['upper_bounds'][0])


def sample(prop, n):
    lo, hi = box(prop)
    return np.random.default_rng(7777).uniform(lo, hi, (n, lo.size)).astype(np.float32)


def counterexample(benchmark, bits, prop):
    lo, hi = box(prop)
    changes_class = lambda w: original(benchmark, w[None]).argmax() != quantized(benchmark, bits, w[None]).argmax()
    x = sample(prop, 4000)
    o = original_classes(benchmark, x)
    for w in x[o != quantized(benchmark, bits, x).argmax(1)][:5]:
        if changes_class(w):
            return w
    a = x[0]
    for b in x[o != o[0]][:20]:
        def crossing(classes):
            s, t, start = 0.0, 1.0, classes(a)[0]
            for _ in range(60):
                m = (s + t) / 2
                s, t = (m, t) if classes(a + m * (b - a))[0] == start else (s, m)
            return s, t
        (s_o, t_o) = crossing(lambda p: original_classes(benchmark, p))
        (s_q, t_q) = crossing(lambda p: quantized(benchmark, bits, p[None]).argmax(1))
        for m in ((t_o + s_q) / 2, (t_q + s_o) / 2):
            w = np.clip(a + m * (b - a), lo, hi).astype(np.float32)
            if changes_class(w):
                return w
    return None


def refuted(benchmark, bits, size):
    """Witnesses by property id, for the properties of this radius where a counterexample was found."""
    found = {p['id']: counterexample(benchmark, bits, p) for p in properties(benchmark, size)}
    return {k: w for k, w in found.items() if w is not None}
