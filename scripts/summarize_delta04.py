#!/usr/bin/env python3
"""Delta 04: NSGA-II (delta 03 runs) against the greedy search, on the Table I configurations, plus the
spread of NSGA-II over seeds. Reads runs/ and, for labels missing there, evidence/table1/ and
evidence/delta04/ (as summarize_table1.py). Writes results/delta04-buscas.csv and results/delta04-sementes.csv and prints Markdown.

storage: sum over layers of bits x parameters (weights and biases), the cost of the weighted objective;
ratio: that storage over the same parameters in float32. search_s: time spent in the bit-width search,
from the 'Busca ...' lines of the harness (runs made from delta 04 on). refuted: properties of the run's
radius where scripts/falsify.py finds a counterexample to the final bits."""
import csv, json, re, statistics
import falsify  # moves into the upstream folder, as upstream requires
import summarize_table1 as t1
from ceg4n.ceg4n import _profile_model

SEARCHES = {'nsgaii': '', 'greedy': '-greedy'}
SEEDS = [7777] + list(range(1, 11))


def search_times(label):
    log = t1.run_dir(label)/'terminal.log'
    return [float(s) for s in re.findall(r'^Busca \w+: \[[^\]]*\] em ([\d.]+) s', log.read_text(), re.M)] if log.exists() else []


def describe(row, suffix):
    label = f"t1-{row['verifier'].lower()}-{row['model']}-r{row['r'].replace('.', '')}{suffix}"
    if suffix == '' and t1.run_dir(label + '-d04').exists():
        label += '-d04'  # NSGA-II repeated on this machine, with search times; same results as delta 03
    result, stats = t1.load_run(label)
    if stats is None:
        return None
    history = sorted((json.loads(h.read_text()) for h in t1.run_dir(label).glob('upstream-output/history-*/*.json')),
                     key=lambda h: h['iteration'])
    sizes = list(_profile_model(row['model']).values())
    final = stats['bits_sequences'][-1]
    storage = sum(b * n for b, n in zip(final, sizes)) if final else None
    times = search_times(label)
    return {
        'run': t1.run_dir(label).relative_to(t1.root).as_posix(),
        'status': t1.classify(stats, result) + ('*' if t1.discarded_in_last_iteration(label, stats) else ''),
        'iter': t1.iterations(stats), 'first_bits': ','.join(map(str, history[0]['bits_sequence'])),
        'bits': ','.join(map(str, final)), 'storage': storage,
        'ratio': round(storage / (32 * sum(sizes)), 3) if final else '',
        'ces': t1.counterexamples(label), 'duration_s': result['duration_seconds'] if result else '',
        'search_s': round(sum(times), 3) if times else '',
        'refuted': ','.join(falsify.refuted(row['model'], final, float(row['r']))) if final else '',
    }


def main():
    with (t1.root/'results/tabela1-artigo.csv').open() as f:
        paper = list(csv.DictReader(f))
    rows = []
    for row in paper:
        for search, suffix in SEARCHES.items():
            d = describe(row, suffix)
            if d:
                rows.append({'model': row['model'], 'verifier': row['verifier'], 'r': row['r'], 'search': search, **d})
    with (t1.root/'results/delta04-buscas.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
    print('| Modelo | Verif. | r | Busca | Estado | It. | Bits 1ª → final | Armaz. (bits) | Razão | CEs | Busca (s) | Total (s) | Refutada |')
    print('|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for r in rows:
        print(f"| {r['model']} | {r['verifier']} | {r['r']} | {r['search']} | {r['status']} | {r['iter']} | "
              f"{r['first_bits']} → {r['bits'] or '-'} | {r['storage'] or '-'} | {r['ratio'] or '-'} | {r['ces']} | "
              f"{r['search_s']} | {r['duration_s']} | {r['refuted'] or '-'} |")

    spread = []
    for row in paper:
        if row['verifier'] != 'NNEQUIV':
            continue
        found = [d for d in (describe(row, f'-s{s}' if s != 7777 else '') for s in SEEDS) if d]
        if not found:
            continue
        storages = [d['storage'] for d in found if d['storage']]
        greedy = describe(row, '-greedy')
        spread.append({'model': row['model'], 'r': row['r'], 'seeds': len(found),
                       'distinct_bits': len({d['bits'] for d in found}),
                       'statuses': ' '.join(sorted({d['status'] for d in found})),
                       'storage_min': min(storages), 'storage_median': statistics.median(storages), 'storage_max': max(storages),
                       'greedy_storage': greedy['storage'] if greedy else '',
                       'bits_seen': ' '.join(sorted({d['bits'] for d in found}))})
    if spread:
        with (t1.root/'results/delta04-sementes.csv').open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(spread[0]), lineterminator='\n'); w.writeheader(); w.writerows(spread)
        print('\n| Modelo | r | Sementes | Bits distintos | Estados | Armaz. NSGA-II (mín / mediana / máx) | Armaz. gulosa |')
        print('|---|---|---|---|---|---|---|')
        for s in spread:
            print(f"| {s['model']} | {s['r']} | {s['seeds']} | {s['distinct_bits']} | {s['statuses']} | "
                  f"{s['storage_min']} / {s['storage_median']} / {s['storage_max']} | {s['greedy_storage']} |")


if __name__ == '__main__':
    main()
