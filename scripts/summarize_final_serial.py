#!/usr/bin/env python3
"""Final seminar: serial repetition of iris_10x2, r=0.05, ESBMC 8.7, seeds 7777/1/2, modes w1 and w8b.

Reads runs/dfin-* (or the compact copy in evidence/final-serial/) and writes results/final-serial.csv with one row
per run: status, iterations, ESBMC witnesses, spurious ones (bits and seconds of the call), float32 search
hits and the slowest ESBMC call. With --archive, also copies result.json, terminal.log and upstream-output to
evidence/final-serial/."""
import csv, json, pathlib, re, shutil, sys

from summarize_table1 import classify

root = pathlib.Path(__file__).resolve().parents[1]
LABELS = [f'dfin-esbmc-iris_10x2-r005-v87-s{s}-{m}' for s in (7777, 1, 2) for m in ('w1', 'w8b')]


def base(label):
    run = root/'runs'/label
    return run if (run/'result.json').exists() else root/'evidence/final-serial'/label


def row(label):
    out = base(label)
    stats = sorted(out.glob('upstream-output/stats-*/*.json'))
    status = classify(json.loads(stats[0].read_text()) if stats else None, json.loads((out/'result.json').read_text()))
    bits, events, iterations = None, [], 0
    for line in (out/'terminal.log').read_text().splitlines():
        if line.startswith('Bits found:'):
            bits = line.split(':', 1)[1].strip().replace(' ', '')
            iterations += 1
        elif line.startswith('D06 '):
            events.append((bits, json.loads(line[4:])))
    wit = [(b, e) for b, e in events if e['evento'] == 'testemunha']
    spurious = [(b, e) for b, e in wit if not e['genuina']]
    if status == 'S' and spurious and spurious[-1][0] == bits:
        status = 'S*'  # success declared right after discarding a spurious witness
    seed, mode = re.search(r'-s(\d+)-(\w+)$', label).groups()
    return dict(semente=seed, modo=mode, status=status, iteracoes=iterations,
                bits_finais=bits, testemunhas=len(wit), espurias=len(spurious),
                espurias_bits_s=' '.join(f"{b}@{e['s']:.0f}s" for b, e in spurious),
                busca_float32_genuina=sum(1 for b, e in events if e['evento'] == 'busca' and e['genuina']),
                maior_chamada_s=round(max(e['s'] for b, e in wit), 1))


def main():
    if '--archive' in sys.argv:
        for label in LABELS:
            src, dst = root/'runs'/label, root/'evidence/final-serial'/label
            dst.mkdir(parents=True, exist_ok=True)
            for name in ('result.json', 'terminal.log'):
                shutil.copy2(src/name, dst/name)
            shutil.copytree(src/'upstream-output', dst/'upstream-output', dirs_exist_ok=True)
    rows = [row(label) for label in LABELS]
    with (root/'results/final-serial.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)


if __name__ == '__main__':
    main()
