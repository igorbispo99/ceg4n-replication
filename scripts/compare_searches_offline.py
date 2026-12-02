#!/usr/bin/env python3
"""Bit-width searches compared on identical inputs, without any verifier.

For each committed NSGA-II run of Table I (evidence/table1/), the CEG4N iterations are replayed: at
iteration k the search receives the property centres plus the counterexamples accepted up to k-1, exactly
what NSGA-II received. The greedy search resumes from its own previous bits, as in a real run. The storage
(sum of bits x parameters) chosen at each iteration is compared with the bits NSGA-II chose, recorded in the
history. Writes results/delta04-offline.csv and prints Markdown."""
import csv, json
import falsify  # moves into the upstream folder, as upstream requires
import greedy_search
from ceg4n.ceg4n import _profile_model
from ceg4n.optimization.objective import CounterExample
from ceg4n.optimizer import OptimizationInstance, OptimizationType, QuantizationBitsOptimizer

root = falsify.root
RULES = ['least-bad', 'coarsest']


def replay(label):
    history = sorted((json.loads(h.read_text()) for h in (root/'evidence/table1'/label).glob('upstream-output/history-*/*.json')),
                     key=lambda h: h['iteration'])
    result = json.loads((root/'evidence/table1'/label/'result.json').read_text())
    benchmark, size = result['benchmark'], result['size']
    props = falsify.properties(benchmark, size)
    sizes = list(_profile_model(benchmark).values())
    storage = lambda bits: sum(b * n for b, n in zip(bits, sizes)) if bits else None
    out = {'nsgaii': [storage(h['bits_sequence']) for h in history]}
    for rule in RULES:
        greedy_search.PLATEAU = rule
        optimizer = QuantizationBitsOptimizer(OptimizationType.NSGAII, _profile_model(benchmark), 'weighted')
        greedy_search.clear_history(optimizer)
        points = [CounterExample(x=p['x'], y=p['y'], shape=p['input_shape']) for p in props]
        chosen = []
        for h in history:
            instance = OptimizationInstance(benchmark=benchmark, params_bounds=(2, 32), counter_examples=list(points),
                                            top=1, epsilon=None)
            chosen.append(greedy_search.optimize(optimizer, instance))
            points += [CounterExample(x=ce['x'], y=ce['y'], shape=points[0].shape) for ce in h['valid_counter_examples']]
        out[rule] = [storage(b) for b in chosen]
        out[rule + '_bits'] = chosen[-1]
    out['nsgaii_bits'] = history[-1]['bits_sequence']
    return out


def main():
    with (root/'results/tabela1-artigo.csv').open() as f:
        paper = list(csv.DictReader(f))
    rows = []
    for row in paper:
        label = f"t1-{row['verifier'].lower()}-{row['model']}-r{row['r'].replace('.', '')}"
        r = replay(label)
        rows.append({'model': row['model'], 'verifier': row['verifier'], 'r': row['r'], 'iterations': len(r['nsgaii']),
                     'nsgaii_bits': ','.join(map(str, r['nsgaii_bits'])), 'nsgaii_storage': r['nsgaii'][-1],
                     **{f'{rule}_bits': ','.join(map(str, r[rule + '_bits'])) for rule in RULES},
                     **{f'{rule}_storage': r[rule][-1] for rule in RULES},
                     'nsgaii_per_iteration': ' '.join(map(str, r['nsgaii'])),
                     **{f'{rule}_per_iteration': ' '.join(map(str, r[rule])) for rule in RULES}})
    with (root/'results/delta04-offline.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
    print('| Modelo | Verif. | r | It. | NSGA-II | Gulosa v1 (least-bad) | Gulosa v2 (coarsest) |')
    print('|---|---|---|---|---|---|---|')
    for r in rows:
        cell = lambda k: f"{r[k + '_bits'] or '-'} ({r[k + '_storage'] or '-'})"
        print(f"| {r['model']} | {r['verifier']} | {r['r']} | {r['iterations']} | {cell('nsgaii')} | {cell('least-bad')} | {cell('coarsest')} |")


if __name__ == '__main__':
    main()
