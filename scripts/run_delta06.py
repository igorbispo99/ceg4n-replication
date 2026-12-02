#!/usr/bin/env python3
"""Delta 06: CEG4N with several ESBMC witnesses per property, ESBMC 6.10 (paper) and 8.6 (current) side by side.

The three Table I runs with r=0.05 (the radius where spurious counterexamples appear, all in property 2.05),
weighted objective, seed 7777, --fixedbv --boolector without --interval-analysis (esbmc/esbmc#10774), in
three modes:
  w1     one witness per property: upstream's control flow (a spurious witness sends CEG4N to the next property)
  w8     up to 8 witnesses per property, the neighborhood of each spurious one excluded from the box
  w8b    w8, and each neighborhood is first searched in float32 for a point where the networks disagree
At most --parallel runs at a time (12 on this 6P+10E laptop CPU, so that ESBMC calls are not slowed into the
20-minute limit), 8.6 and the one-witness 6.10 runs first; each run in its own memory-limited scope.
Finished labels are skipped."""
import argparse, pathlib, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from ceg4n_compat import memory_limit
from concurrent.futures import ThreadPoolExecutor

root = pathlib.Path(__file__).resolve().parents[1]
MODELS = ['iris_4x2', 'iris_10x2', 'iris_15x2']
VERSIONS = {'6.10': 'v610', '8.6': 'v86'}
MODES = {'w1': ['--witnesses', '1'], 'w8': ['--witnesses', '8'], 'w8b': ['--witnesses', '8', '--search-near']}


def label(model, version, mode):
    return f'd06-esbmc-{model}-r005-{VERSIONS[version]}-{mode}'


def runs():
    # Launch order: 8.6 in every mode, 6.10 with one witness, then 6.10 with eight.
    for version, modes in [('8.6', MODES), ('6.10', ['w1']), ('6.10', ['w8', 'w8b'])]:
        for mode in modes:
            for model in MODELS:
                yield model, version, mode


def run(model, version, mode, timeout):
    name = label(model, version, mode)
    out = root/'runs'/name
    if (out/'result.json').exists():
        return name, 'já concluída'
    if out.exists():  # interrupted before writing its record: keep it aside, start again
        out.rename(out.with_name(name + '-interrompida'))
    limit = memory_limit(4)
    cmd = limit + [str(root/'.venv/bin/python'), str(root/'scripts/run_smoke.py'), '--verifier', 'ESBMC', '--benchmark', model,
           '--size', '0.05', '--objective', 'weighted', '--esbmc-encoding', 'fixedbv', '--esbmc-solver', 'boolector',
           '--esbmc-version', version, '--label', name, '--timeout', str(timeout)] + MODES[mode]
    code = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
    return name, code


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--timeout', type=int, default=36000, help='external limit per run, in seconds')
    p.add_argument('--parallel', type=int, default=12)
    p.add_argument('--redes', nargs='+', choices=MODELS, default=MODELS, help='subset of networks (baseline on a new machine)')
    a = p.parse_args()
    todo = [t for t in runs() if t[0] in a.redes]
    with ThreadPoolExecutor(a.parallel) as pool:
        for f in [pool.submit(run, *t, a.timeout) for t in todo]:
            print(*f.result(), flush=True)
