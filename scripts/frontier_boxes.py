#!/usr/bin/env python3
"""Delta 06: the witness loop of CEG4N on the boundary boxes, with the bits fixed.

In a full CEG4N run, whether the search ever reaches bits for which ESBMC returns a spurious point is up to
NSGA-II (on this machine the three iris_4x2 runs ended in QF before that). Here the loop runs directly on the
programs of delta 05 for property 2.05 with r=0.05, the box that contains the decision boundary of the
original network, with the bits where delta 03 and 05 saw spurious counterexamples: the same function CEG4N
runs (ceg4n_compat.witness_loop), with a verifier that calls ESBMC on that fixed program and the replay of
delta 05 (original network on ONNX Runtime, quantized network built by the artifact's quantizer, float32).

  rodar    every (case, version, mode), --parallel at a time (resumable: finished loops are skipped)
  resumir  results/delta06-caixas.csv (one row per loop) and results/delta06-caixas-pontos.csv (one per point)
"""
import argparse, csv, json, os, pathlib, signal, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

root = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'scripts'))
import compare_esbmc_versions as cev  # moves into upstream/ceg4n and makes upstream importable
import numpy as np
import falsify
from ceg4n.ceg4n import Iteration
from ceg4n.optimization.objective import CounterExample
from ceg4n.verifier.base import EquivalenceInstance, EquivalenceSpec, VerificationOutput
from ceg4n_compat import exclusion_harness, search_near, split_counterexamples, trace_classes, witness_loop

WORK = root/'runs/d06-caixas'
HARNESS = root/'evidence/delta05/harness'
CASES = ['iris_4x2-r005-b11_14_14', 'iris_4x2-r005-b12_10_10', 'iris_15x2-r005-b7_6_5',
         'iris_10x2-r005-b8_7_9', 'iris_10x2-r005-b12_12_12']
VERSIONS = {'8.6': root/'.tools/esbmc-8.6/bin/esbmc', '6.10': root/'.tools/esbmc-6.10/bin/esbmc'}
MODES = {'w8': False, 'w8b': True}
WITNESSES, RADIUS, TIMEOUT, PROP = 8, 2.0 ** -10, 1200, '2.05'
FLAGS = cev.D03.split()  # --fixedbv --boolector, without --interval-analysis (esbmc/esbmc#10774)


def jobs():
    for case in CASES:
        for version in VERSIONS:
            for mode in MODES:
                yield case, version, mode


class FixedProgramVerifier:
    """Verifier.verify for one fixed program: ESBMC on the harness with the current exclusions."""
    def __init__(self, case, version, out, store, traces):
        self.src = (HARNESS/case/'main_2_05.c').read_text()
        self.case, self.version, self.out, self.store, self.traces = case, version, out, store, traces
        self.calls = 0

    def verify(self, inst):
        self.calls += 1
        k = self.calls
        prog = self.out/f'main_2_05-k{k}.c'
        prog.write_text(exclusion_harness(self.src, self.store.get(inst.spec.spec_id, []), RADIUS))
        for h in ('original.h', 'quantized.h'):
            if not (self.out/h).exists():
                (self.out/h).write_text((HARNESS/self.case/h).read_text())
        cmd = cev.MEMORY + cev.TIMED + [str(self.out/f'k{k}.time'), str(VERSIONS[self.version]), prog.name] \
            + FLAGS + ['-I.'] + cev.platform_flags(self.version)
        with open(self.out/f'k{k}.txt', 'w') as so:
            proc = subprocess.Popen(cmd, cwd=self.out, stdout=so, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                proc.wait(timeout=TIMEOUT)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
                return VerificationOutput(None, TimeoutError(), None)
        lines = (self.out/f'k{k}.txt').read_text(errors='replace').splitlines()
        if any('VERIFICATION SUCCESSFUL' in l for l in lines):
            return VerificationOutput(None, None, None)
        found = split_counterexamples(lines)
        if not found:
            return VerificationOutput(None, None, RuntimeError(f'ESBMC exit {proc.returncode}'))
        self.traces[:] = trace_classes(lines)
        return VerificationOutput([np.array(x) for _, x in found], None, None)


def replay_classes(model, bits):
    def classes(x):
        x = np.asarray(x, np.float32)
        return falsify.original(model, x).argmax(1), falsify.quantized(model, bits, x).argmax(1)
    return classes


def run(case, version, mode):
    out = WORK/case/f'{version}-{mode}'
    done = out/'resultado.json'
    if done.exists():
        return case, version, mode, 'já concluído'
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob('*'):
        f.unlink()  # an interrupted loop starts again from the first call
    info = json.loads((HARNESS/case/'case.json').read_text())
    model, bits = info['model'], info['bits']
    [p] = [p for p in falsify.properties(model, 0.05) if p['id'] == PROP]
    spec = EquivalenceSpec(spec_id=p['id'], input_ball_size=p['ball_size'], input_lower_bounds=p['lower_bounds'],
                           input_upper_bounds=p['upper_bounds'], input_shape=p['input_shape'], x=p['x'], y=p['y'], top=1)
    inst = EquivalenceInstance(benchmark=model, strategy='DONT', bits_sequence=bits, spec=spec, timeout=TIMEOUT)
    store, traces, log = {}, [], []
    classes = replay_classes(model, bits)
    it = Iteration.__new__(Iteration)
    it._verifier = FixedProgramVerifier(case, version, out, store, traces)
    it._is_valid = lambda ce: bool(np.not_equal(*classes(np.reshape(ce.x, (1, -1)))))
    search = (lambda self, point, s: search_near(point, s.input_lower_bounds, s.input_upper_bounds, RADIUS, classes)) \
        if MODES[mode] else None
    start = time.monotonic()
    (valid, invalid), _, failure = witness_loop(CounterExample, WITNESSES, RADIUS, store, search, traces,
                                                log=lambda line, flush=True: log.append(json.loads(line[4:])))(it, [inst], bits)
    (out/'eventos.jsonl').write_text(''.join(json.dumps(e) + '\n' for e in log))
    result = next((e['resultado'] for e in log if e['evento'] == 'propriedade'), 'limite' if failure == 1 else 'falha')
    done.write_text(json.dumps(dict(case=case, model=model, bits=bits, version=version, mode=mode, resultado=result,
                                    falha=failure, validos=len(valid), espurios=len(invalid),
                                    chamadas=it._verifier.calls, duracao_s=round(time.monotonic() - start, 1)), indent=1))
    return case, version, mode, result


def resumir():
    rows, points = [], []
    for case, version, mode in jobs():
        out = WORK/case/f'{version}-{mode}'
        if not (out/'resultado.json').exists():
            continue
        r = json.loads((out/'resultado.json').read_text())
        ev = [json.loads(l) for l in (out/'eventos.jsonl').read_text().splitlines()]
        # A call killed at the timeout leaves an empty .time file (GNU time never got to write it).
        mems = [int(w[-1]) for w in (t.read_text().split() for t in out.glob('k*.time')) if w and w[-1].isdigit()]
        calls = {e['k']: e['s'] for e in ev if e['evento'] in ('testemunha', 'sucesso', 'limite', 'falha')}
        wit = [e for e in ev if e['evento'] == 'testemunha']
        rows.append(dict(caso=case, rede=r['model'], bits=' '.join(map(str, r['bits'])), versao=version, modo=mode,
                         resultado=r['resultado'], chamadas=r['chamadas'], espurias=sum(not e['genuina'] for e in wit),
                         genuinas=sum(e['genuina'] for e in wit),
                         busca_achou=sum(e['genuina'] for e in ev if e['evento'] == 'busca'),
                         tempo_esbmc_s=round(sum(calls.values()), 1), duracao_s=r['duracao_s'],
                         mem_max_mib=round(max(mems) / 1024) if mems else ''))
        for e in ev:
            if e['evento'] in ('testemunha', 'busca') and e.get('x'):
                x = np.float32(e['x'])
                o = falsify.original(r['model'], x[None])[0]
                # A witness: L-infinity distance to the closest earlier witness of the loop.
                # A point found by the float32 search: distance to the spurious witness it started from.
                ref = [np.float32(w['x']) for w in wit if (w['k'] < e['k'] if e['evento'] == 'testemunha' else w['k'] == e['k'])]
                points.append(dict(caso=case, versao=version, modo=mode, k=e['k'], evento=e['evento'], s=e['s'],
                                   genuino=e['genuina'],
                                   esbmc=' '.join(map(str, e.get('esbmc') or [])),
                                   margem_original=f'{np.sort(o)[-1] - np.sort(o)[-2]:.3g}',
                                   dist=f"{min(float(np.abs(x - q).max()) for q in ref):.3g}" if ref else '',
                                   x=' '.join(f'{v:.9g}' for v in x)))
    docs = root/os.environ.get('CEG4N_DOCS', 'results')  # CEG4N_DOCS=<dir>: baseline of another machine
    for path, data in [(docs/'delta06-caixas.csv', rows), (docs/'delta06-caixas-pontos.csv', points)]:
        if data:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('w', newline='') as f:
                w = csv.DictWriter(f, fieldnames=list(data[0]))
                w.writeheader()
                w.writerows(data)
            print(path.relative_to(root), len(data), 'linhas')
    for r in rows:
        print(f"{r['caso']:26} {r['versao']:4} {r['modo']:3} {r['resultado']:30} chamadas={r['chamadas']} "
              f"esp={r['espurias']} gen={r['genuinas']} busca={r['busca_achou']} {r['duracao_s']:.0f} s")


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('etapa', choices=['rodar', 'resumir'])
    p.add_argument('--parallel', type=int, default=8)
    p.add_argument('--redes', nargs='+', help='only the cases of these networks, e.g. iris_4x2 (baseline on a new machine)')
    a = p.parse_args()
    if a.etapa == 'rodar':
        with ThreadPoolExecutor(a.parallel) as pool:
            for f in [pool.submit(run, *j) for j in jobs() if not a.redes or j[0].split('-')[0] in a.redes]:
                print(*f.result(), flush=True)
    else:
        resumir()
