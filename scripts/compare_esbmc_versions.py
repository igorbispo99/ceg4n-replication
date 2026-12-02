#!/usr/bin/env python3
"""Delta 05: ESBMC versions and --multi-property on fixed Iris harnesses (recommendations of 03/11).

Each harness is the C program CEG4N gives ESBMC for one property of Table I and one bit vector: the final
bits of the delta 03 reproduction or the bits reported in the paper. The same harness is run by several
ESBMC configurations; every counterexample is replayed on the original network (ONNX Runtime) and on the
network built by the artifact's quantizer (PyTorch), as CEG4N does, and the margin of the original network
(top-1 minus top-2 output) at that point is recorded.

  gerar    write the harnesses with the artifact's own code (ESBMCVerifier.prepare_benchmarks)
  rodar    run every configuration on every harness (resumable: finished calls are skipped)
  resumir  parse, replay and write results/delta05-versoes.csv and results/delta05-contraexemplos.csv
  tempo    repeat the radii 0.01 and 0.03 one call at a time on one pinned core (results/delta05-tempos.csv)

Work files go to runs/d05-versoes/; scripts/archive_delta05.py copies a compact record to evidence/.
"""
import argparse, csv, json, os, pathlib, shutil, signal, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

root = pathlib.Path(__file__).resolve().parents[1]
upstream = root/'vendor/ceg4n-experiments'
WORK = root/'runs/d05-versoes'
TOOLS = root/'.tools'
os.environ['PATH'] = f"{TOOLS/'bin'}{os.pathsep}{os.environ['PATH']}"  # onnx2c

# Upstream binds its output folders at import time: point them at a staging area before importing it.
os.chdir(upstream/'ceg4n')
sys.path[:0] = [str(root/'scripts')] + [str(upstream/q) for q in ['ceg4n/src', 'libs/nnenum/src', 'libs/nnequiv/src']]
import ceg4n.constants as constants
STAGE = WORK/'_staging'
for key, suffix in [('OUTPUT_FOLDER', 'upstream-output'), ('ABSTRACTIONS_PATH', 'abstractions'),
                    ('ESBMC_ABSTRACTIONS_PATH', 'abstractions/esbmc'), ('ORIGINAL_FOLDER', 'original'),
                    ('QUANTIZED_FOLDER', 'quantized')]:
    (STAGE/suffix).mkdir(parents=True, exist_ok=True)
    setattr(constants, key, STAGE/suffix)
import numpy as np
import falsify
from ceg4n_compat import memory_limit, pairwise_harness, pin_prefix, split_counterexamples, timed_prefix, trace_classes

MODELS = ['iris_4x2', 'iris_10x2', 'iris_15x2']
SIZES = [0.01, 0.03, 0.05]
TIMEOUT = 1200  # 20 min per property, as in the paper and in delta 03
# Each call runs in its own memory-capped scope where possible (ceg4n_compat.memory_limit): a runaway solver is
# killed alone (ESBMC 8.3 with its default solver once reached 27 GB and the kernel OOM killer ended the session).
MEMORY = memory_limit(8)
TIMED = timed_prefix()
PIN = pin_prefix



def platform_flags(version):
    # macOS releases look for their headers where Homebrew would have put them, or use the system SDK.
    #   8.x: clang builtin headers (stdarg.h, ...) from the Xcode Command Line Tools, same clang major (21).
    #        Do not add the SDK: it would replace ESBMC's own libc/libm models (division by zero in libm).
    #   6.10 / 7.0 (x86-64, run under Rosetta): older clang; needs the SDK headers, and _Float16 in the
    #        SDK's math.h is unknown to it.
    if sys.platform != 'darwin':
        return []
    out = lambda *c: subprocess.run(c, capture_output=True, text=True).stdout.strip()
    if version in ('6.10', '7.0'):
        return [f"-I{out('xcrun', '--show-sdk-path')}/usr/include", '-D_Float16=float']
    return [f"-I{out('xcrun', 'clang', '-print-resource-dir')}/include"]

ESBMC = {'6.10': TOOLS/'esbmc-6.10/bin/esbmc', '7.0': TOOLS/'esbmc-7.0/bin/esbmc',
         '8.5': TOOLS/'bin/esbmc', '8.6': TOOLS/'esbmc-8.6/bin/esbmc', '8.7': TOOLS/'esbmc-8.7/bin/esbmc'}
BASE = '--quiet --force-malloc-success --no-bounds-check --no-div-by-zero-check --no-pointer-check'
ARTIGO = BASE + ' --interval-analysis --fixedbv'   # upstream CMD_TEMPLATE, default solver
D03 = BASE + ' --fixedbv --boolector'              # delta 03: no --interval-analysis, Boolector explicit
# name: (version, flags, harness kind). 'pares' has one assertion per (original, quantized) class pair.
CONFIGS = {
    '6.10-artigo': ('6.10', ARTIGO, 'main'),
    '7.0-artigo': ('7.0', ARTIGO, 'main'),
    '8.5-artigo': ('8.5', ARTIGO, 'main'),
    '8.6-artigo': ('8.6', ARTIGO, 'main'),
    '7.0-d03': ('7.0', D03, 'main'),
    '8.5-d03': ('8.5', D03, 'main'),
    '8.6-d03': ('8.6', D03, 'main'),
    '8.6-d03-mp': ('8.6', D03 + ' --multi-property', 'main'),
    '8.6-pares-mp': ('8.6', D03 + ' --multi-property', 'pares'),
}


def rlabel(size):
    return f"r{str(size).replace('.', '')}"


def repro_bits(model, size):
    # Last bits CEG4N verified in the delta 03 run (the run of iris_15x2 with r=0.05 ended in QF).
    files = (root/'evidence/table1'/f't1-esbmc-{model}-{rlabel(size)}').glob('upstream-output/history-*/*.json')
    its = sorted((json.loads(f.read_text()) for f in files), key=lambda h: h['iteration'])
    return [b for b in (it['bits_sequence'] for it in its) if b][-1]


def paper_bits(model, size):
    with (root/'results/tabela1-artigo.csv').open() as f:
        for row in csv.DictReader(f):
            if row['verifier'] == 'ESBMC' and row['model'] == model and float(row['r']) == size and row['bits']:
                return [int(b) for b in row['bits'].split(',')]


def cases():
    """One case per (model, radius, bits); the paper's bits are a separate case only when they differ."""
    out = []
    for model in MODELS:
        for size in SIZES:
            repro, paper = repro_bits(model, size), paper_bits(model, size)
            origin = 'reproducao+artigo' if repro == paper else 'reproducao'
            out.append(dict(model=model, r=size, bits=repro, origem=origin))
            if paper and paper != repro:
                out.append(dict(model=model, r=size, bits=paper, origem='artigo'))
    for c in out:
        c['case'] = f"{c['model']}-{rlabel(c['r'])}-b{'_'.join(map(str, c['bits']))}"
    return out


def gerar():
    from ceg4n.verifier.base import EquivalenceInstance, EquivalenceSpec, VerifierType
    from ceg4n.verifier.esbmc import ESBMCVerifier
    verifier = ESBMCVerifier(VerifierType.ESBMC)
    for c in cases():
        dest = WORK/'harness'/c['case']
        if (dest/'case.json').exists():
            continue
        dest.mkdir(parents=True, exist_ok=True)
        for prop in falsify.properties(c['model'], c['r']):
            spec = EquivalenceSpec(spec_id=prop['id'], input_ball_size=prop['ball_size'],
                                   input_lower_bounds=prop['lower_bounds'], input_upper_bounds=prop['upper_bounds'],
                                   input_shape=prop['input_shape'], x=prop['x'], y=prop['y'], top=1)
            verifier.prepare_benchmarks(EquivalenceInstance(benchmark=c['model'], strategy='DONT',
                                                            bits_sequence=c['bits'], spec=spec, timeout=TIMEOUT))
            name = f"main_{prop['id'].replace('.', '_')}.c"
            src = STAGE/'abstractions/esbmc'/c['model']
            shutil.copy(src/name, dest/name)
            (dest/name.replace('main_', 'pares_')).write_text(pairwise_harness((src/name).read_text()))
        for h in ('original.h', 'quantized.h'):
            shutil.copy(STAGE/'abstractions/esbmc'/c['model']/h, dest/h)
        (dest/'case.json').write_text(json.dumps(c, indent=1))
        print('harness', c['case'], flush=True)


def tasks():
    for c in cases():
        for harness in sorted((WORK/'harness'/c['case']).glob('main_*.c')):
            for name, (version, flags, kind) in CONFIGS.items():
                yield c, harness, name, version, flags, kind


def run_one(c, harness, name, version, flags, kind, area='out', pin=None):
    out = WORK/area/c['case']/name
    stem = harness.stem.replace('main_', 'prop_')
    record = out/f'{stem}.json'
    if record.exists():
        return
    out.mkdir(parents=True, exist_ok=True)
    target = harness if kind == 'main' else harness.with_name(harness.name.replace('main_', 'pares_'))
    cmd = [str(ESBMC[version]), target.name] + flags.split() + [f'-I{harness.parent}'] + platform_flags(version)
    timing = out/f'{stem}.time'
    start = time.monotonic()
    with open(out/f'{stem}.stdout', 'w') as so, open(out/f'{stem}.stderr', 'w') as se:
        pinned = PIN(pin) if pin is not None else []
        proc = subprocess.Popen(MEMORY + pinned + TIMED + [str(timing)] + cmd, cwd=harness.parent,
                                stdout=so, stderr=se, start_new_session=True)
        try:
            proc.wait(timeout=TIMEOUT)
            timed_out = False
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            timed_out = True
    wall = time.monotonic() - start
    elapsed, rss = (timing.read_text().split()[-2:] if timing.exists() and not timed_out else (None, None))
    record.write_text(json.dumps(dict(case=c['case'], config=name, version=version, harness=target.name,
                                      command=' '.join(cmd), returncode=proc.returncode, timed_out=timed_out,
                                      wall_s=round(wall, 3), time_s=elapsed and float(elapsed),
                                      max_rss_kb=rss and int(rss), cpu=pin), indent=1))
    print(f"{c['case']} {stem} {name}: {'TO' if timed_out else proc.returncode} {wall:.1f} s", flush=True)


def rodar(workers):
    # All configurations of one harness are submitted together, so they share the same CPU contention.
    with ThreadPoolExecutor(workers) as pool:
        for f in [pool.submit(run_one, *t) for t in tasks()]:
            f.result()


TIMING = ['6.10-artigo', '7.0-artigo', '7.0-d03', '8.5-d03', '8.6-d03', '8.6-d03-mp']


def tempo(cpu):
    # Timing pass: radii 0.01 and 0.03 only (every call proves the property in under a minute), one call at a
    # time pinned to one performance core, configurations interleaved per harness. Run on an idle machine.
    for c, harness, name, version, flags, kind in tasks():
        if c['r'] != 0.05 and name in TIMING:
            run_one(c, harness, name, version, flags, kind, area='tempo', pin=cpu)
    rows = []
    for c, harness, name, version, flags, kind in tasks():
        rec = WORK/'tempo'/c['case']/name/(harness.stem.replace('main_', 'prop_') + '.json')
        if rec.exists():
            r = json.loads(rec.read_text())
            text = rec.with_suffix('.stdout').read_text() + rec.with_suffix('.stderr').read_text()
            rows.append(dict(case=c['case'], prop=harness.stem[5:].replace('_', '.'), config=name, cpu=r['cpu'],
                             veredito=verdict(r, text), tempo_s=r['time_s'], mem_mib=round(r['max_rss_kb'] / 1024)))
    with (root/'results/delta05-tempos.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print('results/delta05-tempos.csv', len(rows), 'linhas')


def verdict(rec, text):
    if rec['timed_out']:
        return 'TO'
    if 'irep2_cast_error' in text:
        return 'ERRO'
    if rec['returncode'] in (-9, 137) or 'Command terminated by signal 9' in text:
        return 'MEM'  # killed by the 8 GiB limit of its scope
    lines = [l for l in text.splitlines() if l.startswith('VERIFICATION ')]
    return {'VERIFICATION SUCCESSFUL': 'SUCESSO', 'VERIFICATION FAILED': 'FALHA'}.get(lines[-1] if lines else '', 'ERRO')


def replay(c, x):
    x = np.asarray(x, np.float32)[None]
    o = falsify.original(c['model'], x)[0]
    q = falsify.quantized(c['model'], c['bits'], x)[0]
    top2 = np.sort(o)[-2:]
    return int(o.argmax()), int(q.argmax()), float(top2[1] - top2[0]), o, q


def resumir():
    rows, ces = [], []
    for c, harness, name, version, flags, kind in tasks():
        stem = harness.stem.replace('main_', 'prop_')
        rec_file = WORK/'out'/c['case']/name/f'{stem}.json'
        if not rec_file.exists():
            continue
        rec = json.loads(rec_file.read_text())
        text = (rec_file.with_suffix('.stdout')).read_text() + (rec_file.with_suffix('.stderr')).read_text()
        v = verdict(rec, text)
        found = split_counterexamples(text.splitlines()) if v == 'FALHA' else []
        model_classes = trace_classes(text.splitlines()) if v == 'FALHA' else []
        genuine = 0
        for k, (claim, x) in enumerate(found):
            o, q, margin, out_o, out_q = replay(c, x)
            genuine += o != q
            # What ESBMC computed for the C program at this point (fixed point with --fixedbv), when the trace
            # keeps the two output layers: largest difference from the float32 outputs of each network.
            esbmc = model_classes[k]
            diff = lambda layer, ref: f'{np.abs(np.float32(layer) - ref).max():.3g}'
            two = len(esbmc['outputs']) == 2
            ces.append(dict(case=c['case'], prop=stem[5:].replace('_', '.'), config=name, k=k, claim=claim,
                            x=' '.join(f'{v:.9g}' for v in x), original=o, quantizada=q, genuino=o != q,
                            margem_original=f'{margin:.3g}', esbmc_original=esbmc['original'],
                            esbmc_quantizada=esbmc['quantized'],
                            dif_original=diff(esbmc['outputs'][0], out_o) if two else '',
                            dif_quantizada=diff(esbmc['outputs'][1], out_q) if two else ''))
        rows.append(dict(case=c['case'], model=c['model'], r=c['r'], bits=','.join(map(str, c['bits'])), origem=c['origem'],
                         prop=stem[5:].replace('_', '.'), config=name, versao=version, veredito=v,
                         tempo_s=rec['time_s'] if rec['time_s'] is not None else rec['wall_s'],
                         mem_mib=round(rec['max_rss_kb'] / 1024) if rec['max_rss_kb'] else '',
                         contraexemplos=len(found), genuinos=genuine))
    ce_fields = ['case', 'prop', 'config', 'k', 'claim', 'x', 'original', 'quantizada', 'genuino', 'margem_original',
                 'esbmc_original', 'esbmc_quantizada', 'dif_original', 'dif_quantizada']
    for path, data in [(root/'results/delta05-versoes.csv', rows), (root/'results/delta05-contraexemplos.csv', ces)]:
        with path.open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]) if data else ce_fields)
            w.writeheader()
            w.writerows(data)
        print(path.relative_to(root), len(data), 'linhas')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('etapa', choices=['gerar', 'rodar', 'resumir', 'tempo'])
    p.add_argument('--workers', type=int, default=6)
    p.add_argument('--cpu', type=int, default=2, help="'tempo': logical CPU to pin to (0-7 are performance cores here)")
    a = p.parse_args()
    {'gerar': gerar, 'rodar': lambda: rodar(a.workers), 'resumir': resumir, 'tempo': lambda: tempo(a.cpu)}[a.etapa]()
