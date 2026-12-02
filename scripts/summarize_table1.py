#!/usr/bin/env python3
"""Compare the Table I runs (runs/t1-*) with the values transcribed from the paper.
Writes results/tabela1-reproducao.csv and prints a Markdown table. A label missing from runs/
(git-ignored, e.g. after a fresh clone) is read from the committed evidence/table1/."""
import argparse, csv, json, pathlib

root = pathlib.Path(__file__).resolve().parents[1]

def classify(stats, result):
    """Map one run to the paper's statuses: S, TO, QF, VF. None when the run did not finish."""
    if stats is None:
        if result is None:
            return None
        return 'TO-ext' if result['exit_code'] == 124 else f"erro({result['exit_code']})"
    if len(stats['bits_sequences'][-1]) == 0:
        return 'QF'
    return {0: 'S', 1: 'TO', 2: 'VF'}[stats['failure']]

def run_dir(label):
    for base in (root/'runs', root/'evidence/table1', root/'evidence/delta04', root/'evidence/delta05'):
        if (base/label).exists():
            return base/label
    return root/'runs'/label

def load_run(label):
    out = run_dir(label)
    result = json.loads((out/'result.json').read_text()) if (out/'result.json').exists() else None
    found = sorted(out.glob('upstream-output/stats-*/*.json'))
    stats = json.loads(found[0].read_text()) if found else None
    return result, stats

def iterations(stats):
    # upstream counts from 0 and does not increment on the last iteration
    return stats['iteration'] + 1 if stats else None

def counterexamples(label):
    return sum(len(json.loads(h.read_text())['valid_counter_examples'])
               for h in run_dir(label).glob('upstream-output/history-*/*.json'))

def discarded_in_last_iteration(label, stats):
    """Counterexamples that upstream judged spurious in the last iteration. Upstream skips them and
    still reports success, so that property was not proven for the final bits (shown as S*)."""
    if not stats:
        return 0
    last = run_dir(label).glob(f"upstream-output/history-*/*-iteration-{stats['iteration']}.json")
    return sum(len(json.loads(h.read_text())['invalid_counter_examples']) for h in last)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--suffix', default='', help='same suffix given to run_table1.py')
    a = p.parse_args()
    rows = []
    with (root/'results/tabela1-artigo.csv').open() as f:
        for paper in csv.DictReader(f):
            label = f"t1-{paper['verifier'].lower()}-{paper['model']}-r{paper['r'].replace('.', '')}{a.suffix}"
            result, stats = load_run(label)
            status = classify(stats, result)
            bits = ','.join(map(str, stats['bits_sequences'][-1])) if stats else ''
            rows.append({
                'model': paper['model'], 'verifier': paper['verifier'], 'r': paper['r'],
                'paper_iter': paper['iterations'], 'paper_bits': paper['bits'], 'paper_status': paper['status'],
                'iter': iterations(stats) or '', 'bits': bits, 'status': status or 'pendente',
                'valid_ces': counterexamples(label) if result else '',
                'discarded_last': discarded_in_last_iteration(label, stats),
                'duration_s': result['duration_seconds'] if result else '',
                'status_match': (status == paper['status']) if status else '',
                'bits_match': (bits == paper['bits']) if status else '',
            })
    with (root/f'results/tabela1-reproducao{a.suffix}.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print('| Modelo | Verif. | r | Artigo (it / bits / st) | Obtido (it / bits / st) | CEs | Tempo (s) |')
    print('|---|---|---|---|---|---|---|')
    for r in rows:
        print(f"| {r['model']} | {r['verifier']} | {r['r']} | {r['paper_iter']} / {r['paper_bits'] or '-'} / {r['paper_status']} "
              f"| {r['iter']} / {r['bits'] or '-'} / {r['status']}{'*' if r['discarded_last'] else ''} | {r['valid_ces']} | {r['duration_s']} |")
    done = [r for r in rows if r['status_match'] != '']
    print(f"\nConcluídas: {len(done)}/{len(rows)}; status igual: {sum(r['status_match'] for r in done)}; "
          f"bits iguais: {sum(r['bits_match'] for r in done)}")
    print("* sucesso declarado pelo CEG4N após descartar, na última iteração, um contraexemplo julgado espúrio.")

if __name__ == '__main__':
    main()
