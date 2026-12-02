"""Compatibility adjustments applied in memory; vendor/ is never modified."""
import json
import os
import re
import shutil
import subprocess
import sys
import time

import numpy as np

def _xcrun(*args):
    return subprocess.run(['xcrun', *args], capture_output=True, text=True).stdout.strip()


def macos_esbmc_template(template, version='8'):
    """No-op outside macOS. Appended after '2>&1' on purpose: the shell accepts redirections anywhere.

    8.x (arm64): clang's builtin headers (stdarg.h, ...) from the Xcode Command Line Tools, same clang major
    as the Homebrew llvm@21 the release was linked against; adding the SDK would replace ESBMC's own libm.
    6.10/7.0 (x86-64, under Rosetta): older clang; needs the SDK headers, and _Float16 in the SDK's math.h
    is unknown to it."""
    if sys.platform != 'darwin':
        return template
    if version in ('6.10', '7.0'):
        return f"{template} -I{_xcrun('--show-sdk-path')}/usr/include -D_Float16=float"
    return f"{template} -I{_xcrun('clang', '-print-resource-dir')}/include"


_SYSTEMD_OK = None


def memory_limit(gib):
    """Command prefix that caps a process tree's memory (Linux with a usable `systemd-run --user`), else [].

    Some solvers (Bitwuzla, Z3, CVC5 on these programs) exceed 26 GB within minutes; without a cap the kernel
    OOM killer can end the whole session. When no cap is available a warning is printed and runs are uncapped."""
    global _SYSTEMD_OK
    if _SYSTEMD_OK is None:
        _SYSTEMD_OK = (sys.platform.startswith('linux') and shutil.which('systemd-run') is not None
                       and subprocess.run(['systemd-run', '--user', '--scope', '--quiet', 'true'], capture_output=True).returncode == 0)
        if not _SYSTEMD_OK and sys.platform != 'darwin':
            print('warning: no usable `systemd-run --user`; ESBMC runs are NOT memory-capped (use ulimit or cgroups)', file=sys.stderr)
    return ['systemd-run', '--user', '--scope', '--quiet', '-p', f'MemoryMax={gib}G', '-p', 'MemorySwapMax=0'] if _SYSTEMD_OK else []


def timed_prefix():
    """GNU `time -f '%e %M' -o` where available, otherwise the bundled stand-in (scripts/portable_time.py)."""
    gnu = '/usr/bin/time'
    if sys.platform != 'darwin' and os.path.exists(gnu):
        return [gnu, '-f', '%e %M', '-o']
    return [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'portable_time.py'), '-f', '%e %M', '-o']


def pin_prefix(cpu):
    """`taskset -c CPU` where available (Linux), otherwise no pinning."""
    return ['taskset', '-c', str(cpu)] if shutil.which('taskset') else []


def available_cpus():
    """CPU ids this process may use."""
    return sorted(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else list(range(os.cpu_count() or 1))


SOLVERS = ['bitwuzla', 'boolector', 'z3', 'yices', 'cvc5', 'mathsat']


def patch_esbmc_template(template, encoding='floatbv', solver=None):
    # ESBMC 8.5.0 aborts (irep2_cast_error) on '--interval-analysis --fixedbv'; the upstream
    # template targets an older ESBMC. Keep one of the two flags:
    #   floatbv (delta 02): drop '--fixedbv'; floats use the default IEEE encoding.
    #   fixedbv: the paper's encoding; drop '--interval-analysis' (an optimization) instead.
    if encoding == 'floatbv':
        template = template.replace(' --fixedbv', '')
    elif encoding == 'fixedbv':
        template = template.replace(' --interval-analysis', '')
    elif encoding == 'fixedbv-ia':
        pass  # delta 07: the artifact's own '--interval-analysis --fixedbv'; only ESBMC >= 8.7 runs it (esbmc/esbmc#10774)
    else:
        raise ValueError(encoding)
    if solver:  # ESBMC 8.5.0 defaults to Bitwuzla
        assert solver in SOLVERS, solver
        template += f' --{solver}'
    # ESBMC 8.5.0 also writes its whole report (verdict included) to stderr, which upstream
    # treats as an error; merge it into stdout, where upstream parses the verdict.
    return template + ' 2>&1'


_FLOAT_LITERAL = re.compile(r'-?\d+(?:\.\d*)?(?:e[-+]?\d+)?f')


def parse_esbmc_input_values(lines, encoding='floatbv'):
    # Replacement for ESBMCChecker._process_output. Same trace lines as upstream, but the value
    # is the last float literal after '=': with --fixedbv, ESBMC 8.5.0 prints
    # 'input[(signed long int)i] = (float)((unsigned int)0.704f)', which upstream cannot read,
    # and it repeats each float once per byte (4 lines), so only the first line of each block is kept.
    values = []
    for line in lines:
        if '(input + (signed long int)i' not in line and 'input[(signed long int)i]' not in line:
            continue
        values.append(float(_FLOAT_LITERAL.findall(line.split('=', 1)[1])[-1][:-1]))
    if encoding == 'fixedbv':
        assert len(values) % 4 == 0 and all(v == values[i - i % 4] for i, v in enumerate(values)), \
            'unexpected fixedbv trace layout'
        values = values[::4]
    return np.array(values)


_TOP_ASSERT = re.compile(r'    int property_holds = \(original_prediction==quantized_prediction\);\n'
                         r'    __ESBMC_assert\(property_holds, "Networks not equivalent\."\);')


def pairwise_harness(src, classes=3):
    # Delta 05: the upstream harness checks top-1 equivalence with a single assertion, so ESBMC
    # --multi-property has a single claim to report. Splitting it into one assertion per pair
    # (original class c, quantized class d), c != d, keeps the same property (their conjunction) and
    # lets --multi-property return one counterexample per violated pair.
    asserts = '\n'.join(
        f'    __ESBMC_assert(!(original_prediction=={c} && quantized_prediction=={d}), '
        f'"Networks not equivalent. ({c}->{d})");'
        for c in range(classes) for d in range(classes) if c != d)
    out, n = _TOP_ASSERT.subn(asserts, src)
    assert n == 1, 'unexpected harness layout'
    return out


def split_counterexamples(lines, width=4):
    # Delta 05: one (claim, input) pair per counterexample trace, for ESBMC 6.10 to 8.6 and for
    # --multi-property, which prints one trace per violated claim. Upstream's parser concatenates the
    # input values of all traces. ESBMC 6.x/7.x print each input once ('*(input + (signed long int)i)
    # = 0.739f'); 8.x with --fixedbv repeats it once per byte (see parse_esbmc_input_values).
    found, values = [], []
    lines = list(lines)
    for i, line in enumerate(lines):
        if '(input + (signed long int)i' in line or 'input[(signed long int)i]' in line:
            values.append(float(_FLOAT_LITERAL.findall(line.split('=', 1)[1])[-1][:-1]))
        elif line.startswith('Violated property:'):
            claim = lines[i + 2].strip()
            if len(values) == 4 * width and all(v == values[k - k % 4] for k, v in enumerate(values)):
                values = values[::4]
            assert len(values) == width, f'unexpected trace layout ({len(values)} input values)'
            found.append((claim, values))
            values = []
    return found


_PREDICTION = re.compile(r'^\s*(original|quantized)_prediction = (-?\d+)')
_OUTPUT = re.compile(r'^\s*Y\[\(signed long int\)r\]\[(\d+)\] = ')


def trace_classes(lines, classes=3):
    """Per counterexample trace: the top-1 classes ESBMC computed for the original and the quantized network of
    the C program, under ESBMC's own semantics (fixed point with --fixedbv), and the output layers kept in the
    trace, in execution order (original first). ESBMC 8.x keeps both output layers; older versions slice the
    trace and keep at most one."""
    found, pred, entries = [], {}, []
    for line in lines:
        m = _PREDICTION.match(line)
        if m:
            pred[m.group(1)] = int(m.group(2))
        elif _OUTPUT.match(line):
            entry = (int(_OUTPUT.match(line).group(1)), float(_FLOAT_LITERAL.findall(line.split('=', 1)[1])[-1][:-1]))
            if not entries or entries[-1] != entry:  # 8.x repeats each assignment once per byte
                entries.append(entry)
        elif line.startswith('Violated property:'):
            layers, layer = [], []
            for k, v in entries:  # a layer is a run of indices 0, 1, 2, ...
                if k == 0 and layer:
                    layers.append(layer)
                    layer = []
                layer.append(v)
            layers.append(layer)
            outputs = [l for l in layers if len(l) == classes]
            found.append(dict(original=pred.get('original'), quantized=pred.get('quantized'), outputs=outputs))
            pred, entries = {}, []
    return found


def multi_counterexample_loop(counter_example_type):
    """Iteration.loop for verifiers that return a list of counterexamples per property (delta 05).

    Same control flow as upstream: properties in order, stop at the first property with a valid
    counterexample, and a property whose counterexamples are all spurious counts as verified.
    The only change is that every counterexample of that property is replayed and kept."""
    def loop(self, equivalence_instances, bits_sequence):
        valid_ces, invalid_ces = [], []
        for equivalence_instance in equivalence_instances:
            print(f"\n[{equivalence_instance.benchmark}]:\nVerifying property: {equivalence_instance.spec.spec_id}")
            status = self.verifier.verify(equivalence_instance)
            if status.timeout is not None:
                return ([], []), bits_sequence, 1
            if status.failure is not None:
                return ([], []), bits_sequence, 2
            if status.counterexample is None:
                continue
            print(f"Contraexemplos devolvidos pelo ESBMC: {len(status.counterexample)}", flush=True)
            for values in status.counterexample:
                x = np.reshape(values, equivalence_instance.spec.input_shape).astype(np.float32).tolist()
                ce = counter_example_type(x=x, y=equivalence_instance.spec.y, shape=equivalence_instance.spec.input_shape)
                (valid_ces if self._is_valid(ce) else invalid_ces).append(ce)
            if valid_ces:
                return (valid_ces, invalid_ces), bits_sequence, 0
        return (valid_ces, invalid_ces), bits_sequence, 0
    return loop


_ASSUMPTIONS = '    add_input_assumptions(input, x);\n'


def _c_float(v):
    return f'{float(np.float32(v)):.9g}f'


def exclusion_harness(src, points, radius):
    """Delta 06: the upstream harness with the L-infinity ball of `radius` around each point removed from the box,
    one __ESBMC_assume per point, so that ESBMC has to return another witness of the same property. ESBMC's
    native --all-witnesses cannot do this here: it aborts with Boolector, and with Z3/Bitwuzla it does not
    enumerate nondet inputs stored in an array, which is how the harness reads its input."""
    if not points:
        return src
    assert src.count(_ASSUMPTIONS) == 1, 'unexpected harness layout'
    lines = ['    // delta 06: vizinhancas de testemunhas espurias excluidas da caixa']
    for p in points:
        p = np.asarray(p, np.float32).ravel()
        inside = ' && '.join(f'x[0][{w}] >= {_c_float(p[w] - radius)} && x[0][{w}] <= {_c_float(p[w] + radius)}'
                             for w in range(p.size))
        lines.append(f'    __ESBMC_assume(!({inside}));')
    return src.replace(_ASSUMPTIONS, _ASSUMPTIONS + '\n'.join(lines) + '\n')


def search_near(point, lo, hi, radius, classes, n=4096, seed=7777, steps=60, segments=20):
    """Delta 06: a point where the two networks disagree in float32 inside the L-infinity ball of `radius` around
    a spurious witness, clipped to the box, or None. `classes(X)` returns the top-1 classes (original, quantized)
    of a batch. Sampling first; then, as in falsify.py, bisection of segments from the witness to sampled points
    of another original class: a point between the two decision boundaries is classified differently.
    Not finding one proves nothing about the ball."""
    p = np.asarray(point, np.float32).ravel()
    lo = np.maximum(np.asarray(lo, np.float32).ravel(), p - radius).astype(np.float32)
    hi = np.minimum(np.asarray(hi, np.float32).ravel(), p + radius).astype(np.float32)
    x = np.vstack([p[None], np.random.default_rng(seed).uniform(lo, hi, (n, p.size))]).astype(np.float32)
    o, q = classes(x)
    hit = np.flatnonzero(o != q)
    if hit.size:
        return x[hit[0]]
    for b in x[o != o[0]][:segments]:
        def crossing(k):  # k = 0: original network, 1: quantized network
            s, t, start = 0.0, 1.0, classes(p[None])[k][0]
            for _ in range(steps):
                m = (s + t) / 2
                s, t = (m, t) if classes((p + m * (b - p)).astype(np.float32)[None])[k][0] == start else (s, m)
            return s, t
        (s_o, t_o), (s_q, t_q) = crossing(0), crossing(1)
        for m in ((t_o + s_q) / 2, (t_q + s_o) / 2):
            w = np.clip(p + m * (b - p), lo, hi).astype(np.float32)
            o_w, q_w = classes(w[None])
            if o_w[0] != q_w[0]:
                return w
    return None


def witness_loop(counter_example_type, witnesses, radius, store, search=None, traces=None, log=print):
    """Iteration.loop with up to `witnesses` ESBMC calls per property (delta 06).

    Upstream moves on to the next property as soon as a counterexample of the current one is spurious, and that
    property counts as verified. Here a spurious witness is excluded from the box (exclusion_harness, through
    `store`, which the harness writer reads) and the same property is verified again, until ESBMC returns a
    genuine counterexample, proves the rest of the box, or the cap is reached ('inconclusiva'; the run then goes
    on as upstream would). With `search(self, point, spec)`, the ball of each spurious witness is searched in
    float32 before it is excluded, and a point found there is replayed by Iteration._is_valid like any other.
    Each step is logged as a 'D06 {json}' line."""
    def emit(**record):
        log('D06 ' + json.dumps(record), flush=True)

    def loop(self, equivalence_instances, bits_sequence):
        valid_ces, invalid_ces = [], []
        for equivalence_instance in equivalence_instances:
            spec = equivalence_instance.spec
            print(f"\n[{equivalence_instance.benchmark}]:\nVerifying property: {spec.spec_id}")
            excluded = store[spec.spec_id] = []
            outcome = 'inconclusiva'
            try:
                for k in range(1, witnesses + 1):
                    start = time.monotonic()
                    status = self.verifier.verify(equivalence_instance)
                    seconds = round(time.monotonic() - start, 3)
                    if status.timeout is not None or status.failure is not None:
                        failure = 1 if status.timeout is not None else 2
                        emit(prop=spec.spec_id, k=k, s=seconds, evento='limite' if failure == 1 else 'falha')
                        return ([], []), bits_sequence, failure
                    if status.counterexample is None:
                        outcome = 'verificada' if k == 1 else 'verificada_fora_das_exclusoes'
                        emit(prop=spec.spec_id, k=k, s=seconds, evento='sucesso')
                        break
                    esbmc = list(traces) if traces is not None else []
                    for j, values in enumerate(status.counterexample):
                        x = np.reshape(values, spec.input_shape).astype(np.float32).tolist()
                        ce = counter_example_type(x=x, y=spec.y, shape=spec.input_shape)
                        genuine = bool(self._is_valid(ce))
                        cls = esbmc[j] if j < len(esbmc) else {}
                        emit(prop=spec.spec_id, k=k, s=seconds, evento='testemunha', x=[float(v) for v in np.ravel(values)],
                             genuina=genuine, esbmc=[cls.get('original'), cls.get('quantized')])
                        if genuine:
                            valid_ces.append(ce)
                            continue
                        invalid_ces.append(ce)
                        if search is not None:
                            t0 = time.monotonic()
                            w = search(self, values, spec)
                            found = w is not None and bool(self._is_valid(counter_example_type(
                                x=np.reshape(w, spec.input_shape).astype(np.float32).tolist(), y=spec.y, shape=spec.input_shape)))
                            emit(prop=spec.spec_id, k=k, s=round(time.monotonic() - t0, 3), evento='busca',
                                 x=None if w is None else [float(v) for v in w], genuina=found)
                            if found:
                                valid_ces.append(counter_example_type(
                                    x=np.reshape(w, spec.input_shape).astype(np.float32).tolist(), y=spec.y, shape=spec.input_shape))
                        excluded.append(np.ravel(values))
                    if valid_ces:
                        outcome = 'contraexemplo'
                        break
            finally:
                store.pop(spec.spec_id, None)
            emit(prop=spec.spec_id, evento='propriedade', resultado=outcome, chamadas=k, excluidas=len(excluded))
            if valid_ces:
                return (valid_ces, invalid_ces), bits_sequence, 0
        return (valid_ces, invalid_ces), bits_sequence, 0
    return loop
