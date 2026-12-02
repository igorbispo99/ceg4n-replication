"""Greedy alternative to the NSGA-II bit-width search of CEG4N (delta 04), applied in memory.

It replaces QuantizationBitsOptimizer.optimize and keeps the problem of the weighted objective (Eq. 14):
minimise the sum over layers of bits x parameters, subject to every collected point (property centres and
the counterexamples found so far) keeping the top-1 class of the original network. The search is
deterministic and monotone: it starts at 2 bits per layer, resumes from the bits of the previous CEG4N
iteration and, while some point changes class, adds one bit to a single layer:
  - the layer with fewest parameters among those whose extra bit fixes every point, if any;
  - otherwise the layer whose extra bit most reduces the total top-1 deficit per parameter added;
  - if no single extra bit reduces the deficit, the coarsest layer (fewest bits, then fewest parameters).
The last rule avoids a plateau found in the first version ('least-bad', kept for comparison), which took
the least harmful step instead and could climb one layer to the upper bound without progress.
When every layer is at the upper bound it gives up with an empty sequence (QF in the summary)."""
import numpy as np
import torch
from ceg4n.nn import model_provider
from ceg4n.quantization.static import quantization_strategy

LOWER, UPPER = 2, 31  # NSGA-II variables are Integer(2, 31) (params_bounds (2, 32))
PLATEAU = 'coarsest'  # 'least-bad': first version, used by the runs labelled -greedy-v1


def top1_deficit(benchmark, bits, x, labels):
    """Points whose class changes, and the summed margin by which the original class is beaten."""
    with torch.no_grad():
        q = quantization_strategy.quantize(benchmark, list(bits)).model.eval()(x).numpy()
    broken = int((q.argmax(1) != labels).sum())
    target = q[np.arange(len(q)), labels].copy()
    q[np.arange(len(q)), labels] = -np.inf
    return broken, float(np.maximum(0.0, q.max(1) - target).sum())


def optimize(self, instance, generations=None):
    assert instance.top, 'greedy search implemented for top-1 equivalence only'
    x = torch.from_numpy(np.concatenate([np.asarray(ce.x, np.float32) for ce in instance.counter_examples]))
    with torch.no_grad():
        labels = model_provider(instance.benchmark).model.eval()(x).numpy().argmax(1)
    sizes = list(self.neurons_profile.values())
    bits = list(getattr(self, 'greedy_bits', None) or [LOWER] * len(sizes))
    self.evaluations = 1
    broken, deficit = top1_deficit(instance.benchmark, bits, x, labels)
    while broken:
        candidates = {}
        for layer in range(len(bits)):
            if bits[layer] < UPPER:
                candidate = bits[:layer] + [bits[layer] + 1] + bits[layer + 1:]
                candidates[layer] = top1_deficit(instance.benchmark, candidate, x, labels)
        self.evaluations += len(candidates)
        if not candidates:
            self.greedy_bits = None
            return []
        fixing = [layer for layer, (b, _) in candidates.items() if b == 0]
        improving = [layer for layer, (_, d) in candidates.items() if d < deficit]
        if fixing:
            layer = min(fixing, key=lambda l: (sizes[l], l))
        elif improving or PLATEAU == 'least-bad':
            layer = max(improving or candidates, key=lambda l: ((deficit - candidates[l][1]) / sizes[l], -l))
        else:  # no single extra bit helps: refine the coarsest layer
            layer = min(candidates, key=lambda l: (bits[l], sizes[l], l))
        bits[layer] += 1
        broken, deficit = candidates[layer]
    self.greedy_bits = list(bits)
    return list(bits)


def clear_history(self):
    self.history = set()
    self.greedy_bits = None
