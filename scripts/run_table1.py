#!/usr/bin/env python3
"""Run the Table I (Iris) grid of the paper: 3 models x 3 radii per verifier.
One sequential stream per verifier, both streams in parallel. Finished labels are skipped,
so the script can be relaunched after an interruption."""
import argparse, datetime, pathlib, subprocess, sys, threading

root = pathlib.Path(__file__).resolve().parents[1]
MODELS = ['iris_4x2', 'iris_10x2', 'iris_15x2']
SIZES = [0.01, 0.03, 0.05]

def label(verifier, model, size, suffix=''):
    return f"t1-{verifier.lower()}-{model}-r{str(size).replace('.', '')}{suffix}"

def run_suffix(search, seed, suffix=''):
    # Runs that differ from delta 03 (NSGA-II, seed 7777) never share its labels.
    return ('-greedy' if search == 'greedy' else '') + (f'-s{seed}' if seed != 7777 else '') + suffix

def stream(verifier, timeout, objective, options, suffix):
    for model in MODELS:
        for size in SIZES:
            name = label(verifier, model, size, suffix)
            out = root/'runs'/name
            if (out/'result.json').exists():
                print(f'[{verifier}] {name}: já concluída, pulando', flush=True); continue
            if out.exists():  # interrupted earlier: keep it aside, never overwrite evidence
                out.rename(out.with_name(name + '-interrompida-' + datetime.datetime.now().strftime('%Y%m%d%H%M%S')))
            print(f'[{verifier}] {name}: iniciando', flush=True)
            cmd = [sys.executable, str(root/'scripts/run_smoke.py'), '--verifier', verifier, '--benchmark', model,
                   '--size', str(size), '--objective', objective, '--label', name, '--timeout', str(timeout)] + options
            code = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
            print(f'[{verifier}] {name}: saída {code}', flush=True)

p = argparse.ArgumentParser()
p.add_argument('--verifiers', nargs='+', choices=['ESBMC', 'NNEQUIV'], default=['ESBMC', 'NNEQUIV'])
p.add_argument('--timeout', type=int, default=8*3600, help='external limit per run; each property already has the upstream 20 min limit')
p.add_argument('--objective', default='weighted')
p.add_argument('--esbmc-encoding', default='floatbv')
p.add_argument('--esbmc-solver', default=None)
p.add_argument('--suffix', default='', help="appended to every label (e.g. '-floatbv-bitwuzla') to keep another configuration apart")
p.add_argument('--search', choices=['nsgaii', 'greedy'], default='nsgaii', help="'greedy' adds '-greedy' to the labels")
p.add_argument('--seed', type=int, default=7777, help="other than 7777 adds '-s<seed>' to the labels")
p.add_argument('--esbmc-version', default='8.5', help='delta 05; with --multi-property/--pairwise, use --suffix to keep the labels apart')
p.add_argument('--multi-property', action='store_true')
p.add_argument('--pairwise', action='store_true')
p.add_argument('--sizes', nargs='+', type=float, default=SIZES)
a = p.parse_args()
SIZES[:] = a.sizes
options = ['--esbmc-encoding', a.esbmc_encoding] + (['--esbmc-solver', a.esbmc_solver] if a.esbmc_solver else [])
options += ['--search', a.search, '--seed', str(a.seed), '--esbmc-version', a.esbmc_version]
options += ['--multi-property'] * a.multi_property + ['--pairwise'] * a.pairwise
threads = [threading.Thread(target=stream, args=(v, a.timeout, a.objective, options, run_suffix(a.search, a.seed, a.suffix)))
           for v in a.verifiers]
for t in threads: t.start()
for t in threads: t.join()
