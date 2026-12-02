#!/usr/bin/env python3
"""LaTeX table bodies of the delta 04 report, from the CSVs written by summarize_delta04.py and
compare_searches_offline.py. Writes seminar/latex/tabelas-d04/*.tex (rows only; the report holds the headers)."""
import csv, pathlib

root = pathlib.Path(__file__).resolve().parents[1]
out = root/'seminar/latex/tabelas-d04'
NAMES = {'iris_4x2': r'\code{iris_4x2}', 'iris_10x2': r'\code{iris_10x2}', 'iris_15x2': r'\code{iris_15x2}'}
VERIFIERS = {'ESBMC': 'ESBMC', 'NNEQUIV': 'NNEquiv'}


def read(name):
    with (root/'results'/name).open() as f:
        return list(csv.DictReader(f))


def num(value, digits=1):
    return f'{float(value):.{digits}f}'.replace('.', ',') if value not in ('', None) else '---'


def radius(r):
    return r.replace('.', ',')


def blocks(rows, line):
    """Rows grouped by model with \\multirow and \\midrule between models."""
    lines, models = [], list(dict.fromkeys(r['model'] for r in rows))
    for i, model in enumerate(models):
        group = [r for r in rows if r['model'] == model]
        for j, r in enumerate(group):
            first = rf"\multirow{{{len(group)}}}{{*}}{{{NAMES[model]}}}" if j == 0 else ''
            lines.append(first + ' & ' + line(r) + r'\\')
        if i < len(models) - 1:
            lines.append(r'\midrule')
    return '\n'.join(lines) + '\n'


def offline():
    rows = read('delta04-offline.csv')
    def line(r):
        cells = [VERIFIERS[r['verifier']], radius(r['r']), r['iterations']]
        best = min(int(r[k]) for k in ('nsgaii_storage', 'coarsest_storage') if r[k])
        for k in ('nsgaii', 'least-bad', 'coarsest'):
            s = r[k + '_storage']
            text = f"{r[k + '_bits'] or '---'} & {s or '---'}"
            cells.append(text.replace(f'& {best}', rf'& \textbf{{{best}}}') if k != 'least-bad' and s == str(best) else text)
        return ' & '.join(cells)
    (out/'offline.tex').write_text(blocks(rows, line))


def live(verifier):
    rows = [r for r in read('delta04-buscas.csv') if r['verifier'] == verifier]
    def line(r):
        search = 'NSGA-II' if r['search'] == 'nsgaii' else 'gulosa'
        bits = f"{r['first_bits']} $\\to$ {r['bits'] or '---'}"
        return ' & '.join([radius(r['r']) if r['search'] == 'nsgaii' else '', search, r['status'],
                           r['iter'], bits, r['storage'] or '---', r['ces'], num(r['search_s'], 2) if r['search_s'] else '---',
                           num(r['duration_s']), r['refuted'] or '---'])
    (out/f'{verifier.lower()}.tex').write_text(blocks(rows, line))


def seeds():
    rows = read('delta04-sementes.csv')
    def line(r):
        return ' & '.join([radius(r['r']), r['distinct_bits'], r['statuses'],
                           f"{r['storage_min']} / {num(r['storage_median'], 0)} / {r['storage_max']}", r['greedy_storage']])
    (out/'sementes.tex').write_text(blocks(rows, line))


if __name__ == '__main__':
    out.mkdir(parents=True, exist_ok=True)
    offline(); live('NNEQUIV'); live('ESBMC'); seeds()
    print('\n'.join(str(p.relative_to(root)) for p in sorted(out.glob('*.tex'))))
