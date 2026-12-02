#!/usr/bin/env python3
"""Delta 06: ESBMC 6.10 (the paper's version) and 8.6 (current) side by side on the 36 harnesses of delta 05.

Asked in the class of 10/11: the two versions under the same conditions (same benchmarks and parameters,
Boolector fixed), with time and memory together. The artifact's command (--interval-analysis --fixedbv) cannot
run on 8.5/8.6 (esbmc/esbmc#10774), so the comparison uses the options both versions accept:
--fixedbv --boolector without --interval-analysis. 6.10 with the artifact's command is kept as the reference
of the paper. Every call runs in its own memory-limited scope, pinned to its own core; the three configurations
of a harness run at the same time, so they share the same machine load.

  rodar    run the 108 calls (resumable)
  resumir  results/delta06-lado-a-lado.csv
  tempo    radii 0.01 and 0.03 again, one call at a time on one CPU, the three configurations interleaved per
           harness (results/delta06-tempos.csv). WSL's virtual CPUs are scheduled by Windows on performance and
           efficiency cores alike, so single calls are noisy; interleaving keeps the comparison fair.
"""
import argparse, csv, json, queue, shutil
from concurrent.futures import ThreadPoolExecutor

import compare_esbmc_versions as cev
from ceg4n_compat import available_cpus, split_counterexamples

root = cev.root
cev.WORK = root/'runs/d06-lado'
cev.CONFIGS = {
    '6.10-artigo': ('6.10', cev.ARTIGO, 'main'),
    '6.10-d03': ('6.10', cev.D03, 'main'),
    '8.6-d03': ('8.6', cev.D03, 'main'),
}


def harnesses():
    for src in sorted((root/'evidence/delta05/harness').iterdir()):
        dest = cev.WORK/'harness'/src.name
        if not dest.exists():
            shutil.copytree(src, dest)


def rodar(cpus):
    harnesses()
    free = queue.Queue()
    for c in cpus:
        free.put(c)

    def job(task):
        core = free.get()
        try:
            cev.run_one(*task, area='out', pin=core)
        finally:
            free.put(core)
    with ThreadPoolExecutor(len(cpus)) as pool:
        for f in [pool.submit(job, t) for t in cev.tasks()]:
            f.result()


def seconds(rec):
    """Elapsed time of one call. /usr/bin/time reads the wall clock, which WSL may step forward when it resyncs with
    the host (one call of the timing pass: 1417 s against 177 s monotonic, 173 s on a rerun); the runner's own
    monotonic time is used whenever the two disagree by more than 5 %."""
    t, wall = rec['time_s'], rec['wall_s']
    return wall if t is None or (wall and abs(t - wall) > 0.05 * wall + 1) else t


def resumir():
    rows = []
    for c, harness, name, version, flags, kind in cev.tasks():
        stem = harness.stem.replace('main_', 'prop_')
        rec_file = cev.WORK/'out'/c['case']/name/f'{stem}.json'
        if not rec_file.exists():
            continue
        rec = json.loads(rec_file.read_text())
        text = rec_file.with_suffix('.stdout').read_text() + rec_file.with_suffix('.stderr').read_text()
        v = cev.verdict(rec, text)
        found = split_counterexamples(text.splitlines()) if v == 'FALHA' else []
        replays = [cev.replay(c, x) for _, x in found]
        rows.append(dict(case=c['case'], model=c['model'], r=c['r'], bits=','.join(map(str, c['bits'])),
                         prop=stem[5:].replace('_', '.'), config=name, versao=version, veredito=v,
                         tempo_s=seconds(rec),
                         mem_mib=round(rec['max_rss_kb'] / 1024) if rec['max_rss_kb'] else '',
                         cpu=rec['cpu'], contraexemplos=len(found), genuinos=sum(o != q for o, q, *_ in replays),
                         x=' | '.join(' '.join(f'{v:.9g}' for v in x) for _, x in found),
                         margem_original=' | '.join(f'{m:.3g}' for _, _, m, *_ in replays)))
    path = root/'results/delta06-lado-a-lado.csv'
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(path.relative_to(root), len(rows), 'linhas')


def tempo(cpu):
    harnesses()
    for c, harness, name, version, flags, kind in cev.tasks():
        if c['r'] != 0.05:
            cev.run_one(c, harness, name, version, flags, kind, area='tempo', pin=cpu)
    rows = []
    for c, harness, name, version, flags, kind in cev.tasks():
        rec = cev.WORK/'tempo'/c['case']/name/(harness.stem.replace('main_', 'prop_') + '.json')
        if rec.exists():
            r = json.loads(rec.read_text())
            text = rec.with_suffix('.stdout').read_text() + rec.with_suffix('.stderr').read_text()
            rows.append(dict(case=c['case'], prop=harness.stem[5:].replace('_', '.'), config=name, cpu=r['cpu'],
                             veredito=cev.verdict(r, text), tempo_s=seconds(r), mem_mib=round(r['max_rss_kb'] / 1024)))
    path = root/'results/delta06-tempos.csv'
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(path.relative_to(root), len(rows), 'linhas')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('etapa', choices=['rodar', 'resumir', 'tempo'])
    p.add_argument('--cpus', default=None, help="'rodar': cores to pin the calls to, one call per core, 'LO-HI' or 'A,B,C' (default: every core available to this process)")
    p.add_argument('--cpu', type=int, default=2, help="'tempo': the one CPU to pin to")
    a = p.parse_args()
    if a.cpus is None:
        cpus = available_cpus()
    elif '-' in a.cpus:
        lo, hi = map(int, a.cpus.split('-'))
        cpus = list(range(lo, hi + 1))
    else:
        cpus = [int(c) for c in a.cpus.split(',')]
    {'rodar': lambda: rodar(cpus), 'resumir': resumir, 'tempo': lambda: tempo(a.cpu)}[a.etapa]()
