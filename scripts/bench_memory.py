#!/usr/bin/env python3
"""Peak memory of ESBMC and CEG4N runs for several encodings, solvers and networks.

Each job runs in its own process group and its whole process tree is sampled with psutil (sum of RSS).
Jobs run in tiers: several in parallel under a small memory cap, then the ones that hit the cap again,
from scratch, with a larger cap and fewer at a time, so the machine never runs out of memory.
ESBMC jobs use the C harnesses committed in evidence/table1/ (final bits of each run); CEG4N jobs go
through run_smoke.py and keep their output in runs/membench/. Results are appended to a JSONL file."""
import argparse, json, os, pathlib, re, signal, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
import psutil

root = pathlib.Path(__file__).resolve().parents[1]
upstream = root/'vendor/ceg4n-experiments'
sys.path[:0] = [str(root/'scripts'), str(upstream/'ceg4n/src')]
from ceg4n_compat import macos_esbmc_template, patch_esbmc_template
CMD_TEMPLATE = """@esbmc @benchmark --quiet --force-malloc-success --no-bounds-check --no-div-by-zero-check --no-pointer-check --interval-analysis --fixedbv @HEADERS"""  # ceg4n.constants
GiB = 2**30
out_dir = root/'runs/membench'
env = dict(os.environ, PATH=str(root/'.tools/bin') + os.pathsep + os.environ['PATH'])

# Committed harnesses: (Table I run, file), bits of that run's last verification in the comment.
HARNESSES = {
    'iris_4x2/1.01': ('t1-esbmc-iris_4x2-r001', 'main_1_01.c'),     # [3,3,3], 7 s in delta 03
    'iris_4x2/2.05': ('t1-esbmc-iris_4x2-r005', 'main_2_05.c'),     # [11,14,14], boundary point
    'iris_10x2/1.01': ('t1-esbmc-iris_10x2-r001', 'main_1_01.c'),   # [4,2,4], 73 s
    'iris_10x2/2.05': ('t1-esbmc-iris_10x2-r005', 'main_2_05.c'),   # [12,12,12], timed out at 20 min
    'iris_15x2/2.03': ('t1-esbmc-iris_15x2-r003', 'main_2_03.c'),   # [2,2,3]
    'iris_15x2/2.05': ('t1-esbmc-iris_15x2-r005', 'main_2_05.c'),   # [7,6,5], counterexample
}
# encoding, solver (None: ESBMC 8.5.0 default, Bitwuzla). floatbv keeps --interval-analysis.
CONFIGS = {
    'fixedbv-boolector': ('fixedbv', 'boolector'),  # delta 03
    'floatbv-bitwuzla': ('floatbv', None),          # delta 02; next step 2 of docs/pt/retomada.md
    'floatbv-boolector': ('floatbv', 'boolector'),
    'fixedbv-bitwuzla': ('fixedbv', 'bitwuzla'),
    'floatbv-cvc5': ('floatbv', 'cvc5'),
    'floatbv-z3': ('floatbv', 'z3'),
}


def esbmc_job(harness, config):
    label, name = HARNESSES[harness]
    path = next((root/'evidence/table1'/label).glob(f'abstractions/esbmc/*/{name}'))
    cmd = macos_esbmc_template(patch_esbmc_template(CMD_TEMPLATE, *CONFIGS[config]))
    cmd = cmd.replace('@benchmark', str(path)).replace('@esbmc', 'esbmc').replace('@HEADERS', f'-I{path.parent}')
    return {'name': f'esbmc {harness} {config}', 'cmd': cmd, 'shell': True, 'limit': 20 * 60}


def ceg4n_job(verifier, benchmark, size, prop=None, limit=40 * 60):
    name = f"ceg4n {verifier.lower()} {benchmark} r{size}" + (f' p{prop}' if prop else '')
    label = 'membench/' + re.sub(r'[^\w.-]+', '-', name)
    cmd = [sys.executable, str(root/'scripts/run_smoke.py'), '--verifier', verifier, '--benchmark', benchmark,
           '--size', str(size), '--objective', 'weighted', '--label', label, '--timeout', str(limit)]
    if verifier == 'ESBMC':
        cmd += ['--esbmc-encoding', 'fixedbv', '--esbmc-solver', 'boolector']
    if prop:
        cmd += ['--property-id', prop]
    return {'name': name, 'cmd': cmd, 'shell': False, 'limit': limit + 60, 'run_dir': str(root/'runs'/label)}


def jobs():
    yield from (esbmc_job(h, c) for h in HARNESSES for c in CONFIGS
                if c != 'floatbv-z3' or h in ('iris_4x2/1.01', 'iris_10x2/1.01'))
    # Whole runs with the delta 03 configuration: Python, onnx2c and ESBMC together.
    yield ceg4n_job('ESBMC', 'iris_4x2', 0.01)
    yield ceg4n_job('ESBMC', 'iris_10x2', 0.01)
    yield ceg4n_job('NNEQUIV', 'iris_15x2', 0.05)
    # Table II (Seeds) of the paper.
    for benchmark in ('seeds_2x1', 'seeds_15x1'):
        for verifier in ('ESBMC', 'NNEQUIV'):
            yield ceg4n_job(verifier, benchmark, 0.05)
    # Scale probes outside the project scope: one property of a larger network.
    for verifier in ('ESBMC', 'NNEQUIV'):
        yield ceg4n_job(verifier, 'mnist_64_10x2', 0.01, '1.01', limit=25 * 60)
        yield ceg4n_job(verifier, 'ACASXU_run2a_1_1_batch_2000', 0.1, '3.1', limit=25 * 60)


def tree(pid):
    try:
        p = psutil.Process(pid)
        return [p] + p.children(recursive=True)
    except psutil.NoSuchProcess:
        return []


def measure(job, cap):
    log = out_dir/(re.sub(r'[^\w.-]+', '_', job['name']) + '.log')
    start = time.monotonic()
    with log.open('w') as f:
        proc = subprocess.Popen(job['cmd'], shell=job['shell'], cwd=str(out_dir), env=env, stdout=f,
                                stderr=subprocess.STDOUT, start_new_session=True)
        peak, by_name, timeline, outcome, next_mark = 0, {}, [], None, 0.0
        while proc.poll() is None:
            elapsed = time.monotonic() - start
            total = 0
            for p in tree(proc.pid):
                try:
                    rss = p.memory_info().rss
                    name = p.name()
                except psutil.Error:
                    continue
                total += rss
                by_name[name] = max(by_name.get(name, 0), rss)
            peak = max(peak, total)
            if elapsed >= next_mark:
                timeline.append([round(elapsed), round(total / GiB, 3)])
                next_mark += 10
            if total > cap or elapsed > job['limit']:
                outcome = 'memcap' if total > cap else 'timeout'
                os.killpg(proc.pid, signal.SIGKILL)
                break
            time.sleep(0.2)
        proc.wait()
    text = log.read_text(errors='replace')
    verdicts = re.findall(r'VERIFICATION \w+', text)
    return {'job': job['name'], 'cap_gib': cap / GiB, 'outcome': outcome or f'exit {proc.returncode}',
            'seconds': round(time.monotonic() - start, 1), 'peak_gib': round(peak / GiB, 3),
            'peak_by_process_gib': {k: round(v / GiB, 3) for k, v in sorted(by_name.items(), key=lambda kv: -kv[1])[:4]},
            'verdict': verdicts[-1] if verdicts else None, 'timeline': timeline, 'log': str(log.relative_to(root))}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--only', default='', help='regex on job names')
    p.add_argument('--tiers', default='5x5,2x12,1x26', help='parallel jobs x memory cap (GiB) per tier')
    p.add_argument('--out', default=str(out_dir/'results.jsonl'))
    p.add_argument('--list', action='store_true')
    a = p.parse_args()
    pending = [j for j in jobs() if re.search(a.only, j['name'])]
    if a.list:
        print('\n'.join(j['name'] for j in pending)); return
    out_dir.mkdir(parents=True, exist_ok=True)
    lock = threading.Lock()
    for tier in a.tiers.split(','):
        parallel, cap = (int(v) for v in tier.split('x'))
        print(f'== tier: {parallel} in parallel, cap {cap} GiB, {len(pending)} jobs', flush=True)
        def run(job):
            for d in [job.get('run_dir')]:
                if d and pathlib.Path(d).exists():  # rerun of a job that hit the cap
                    subprocess.run(['rm', '-rf', d])
            r = measure(job, cap * GiB)
            with lock, open(a.out, 'a') as f:
                f.write(json.dumps(r) + '\n')
            print(f"{r['job']:58} {r['outcome']:10} {r['seconds']:7.0f}s peak {r['peak_gib']:6.2f} GiB {r['verdict'] or ''}", flush=True)
            return job, r
        with ThreadPoolExecutor(parallel) as pool:
            results = list(pool.map(run, pending))
        pending = [job for job, r in results if r['outcome'] == 'memcap']
        if not pending:
            break


if __name__ == '__main__':
    main()
