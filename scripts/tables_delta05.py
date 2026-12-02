#!/usr/bin/env python3
"""LaTeX table rows of the delta 05 report, from results/delta05-versoes.csv, results/delta05-contraexemplos.csv
and results/delta05-tempos.csv (pinned timing pass), into seminar/latex/tabelas-d05/."""
import collections, csv, pathlib, statistics

root = pathlib.Path(__file__).resolve().parents[1]
out = root/'seminar/latex/tabelas-d05'
out.mkdir(parents=True, exist_ok=True)
read = lambda name: list(csv.DictReader((root/'results'/name).open()))
rows = read('delta05-versoes.csv')
ces = read('delta05-contraexemplos.csv')
GRID = ['6.10-artigo', '7.0-artigo', '7.0-d03', '8.5-d03', '8.6-d03', '8.6-d03-mp', '8.6-pares-mp']
NAMES = {'6.10-artigo': '6.10, artefato', '7.0-artigo': '7.0, artefato', '8.5-artigo': '8.5.0, artefato',
         '8.6-artigo': '8.6.0, artefato', '7.0-d03': '7.0, delta 03', '8.5-d03': '8.5.0, delta 03',
         '8.6-d03': '8.6.0, delta 03', '8.6-d03-mp': '8.6.0, delta 03, MP', '8.6-pares-mp': '8.6.0, pares, MP'}
model = lambda m: '\\code{' + m + '}'
num = lambda v, d=1: f'{float(v):.{d}f}'.replace('.', '{,}')
r_ = lambda r: num(r, 2)


def sci(v):
    # 0.000247 -> 2,5e-4 (LaTeX)
    m, e = f'{float(v):.1e}'.split('e')
    return f"${m.replace('.', '{,}')}\\cdot 10^{{{int(e)}}}$"


def write(name, lines):
    (out/f'{name}.tex').write_text('\n'.join(lines) + '\n')


def cell(row):
    v = row['veredito']
    if v == 'TO':
        return 'TO'
    if v == 'ERRO':
        return 'erro'
    if v == 'MEM':
        return 'mem'
    t = num(row['tempo_s'], 0 if float(row['tempo_s']) >= 100 else 1)
    if v == 'SUCESSO':
        return f'S {t}'
    n, g = int(row['contraexemplos']), int(row['genuinos'])
    mark = f'F{n}/{g}' if row['config'] == '8.6-pares-mp' else ('F' if g else 'F$^\\circ$')
    return f'{mark} {t}'


# Table: one row per (case, property), one column per configuration.
by = {(r['case'], r['prop'], r['config']): r for r in rows}
keys = list(dict.fromkeys((r['case'], r['prop']) for r in rows))
lines, last = [], None
for case, prop in keys:
    first = by.get((case, prop, '6.10-artigo')) or next(r for r in rows if r['case'] == case)
    head = (first['model'], first['r'], first['bits'])
    if last and last[:2] != head[:2]:
        lines.append('\\addlinespace[2pt]')
    label = [model(head[0]), r_(head[1]), '[' + head[2] + ']' + ('$^a$' if first['origem'] == 'artigo' else '')] if head != last else ['', '', '']
    last = head
    lines.append(' & '.join(label + [prop] + [cell(by[(case, prop, c)]) if (case, prop, c) in by else '--' for c in GRID]) + r' \\')
write('grade', lines)

# Table: aggregate per configuration.
finished = lambda case, prop, c: (case, prop, c) in by and by[(case, prop, c)]['veredito'] in ('SUCESSO', 'FALHA')
common = {(case, prop) for case, prop in keys if all(finished(case, prop, c) for c in GRID)}
(out/'comuns.tex').write_text(str(len(common)))
agg = []
for c in GRID + ['8.5-artigo', '8.6-artigo']:
    rs = [r for r in rows if r['config'] == c]
    if not rs:
        continue
    count = collections.Counter(r['veredito'] for r in rs)
    assert not count['MEM'], c
    # Times over the calls that every grid configuration finished, so the sums compare the same work.
    done = [float(r['tempo_s']) for r in rs if (r['case'], r['prop']) in common and r['veredito'] in ('SUCESSO', 'FALHA')]
    mem = max(int(r['mem_mib']) for r in rs if r['mem_mib'])
    n_ce = sum(int(r['contraexemplos']) for r in rs)
    n_g = sum(int(r['genuinos']) for r in rs)
    agg.append(' & '.join([NAMES[c], str(len(rs)), str(count['SUCESSO']), str(count['FALHA']), str(count['TO']), str(count['ERRO']),
                           num(sum(done) / 60, 1) if done else '--', num(statistics.median(done), 1) if done else '--',
                           str(mem), f'{n_ce}/{n_g}' if count['FALHA'] else '--']) + r' \\')
write('agregado', agg)

# Table: counterexamples of property 2.05 (radius 0.05), with the original margin.
lines = []
for r in ces:
    case = r['case']
    lines.append(' & '.join([model(case.split('-r0')[0]), '[' + case.split('-b')[1].replace('_', ',') + ']', NAMES[r['config']],
                             r['claim'].replace('Networks not equivalent.', '').strip().replace('->', '$\\to$') or 'top-1',
                             f"{r['esbmc_original']} $\\to$ {r['esbmc_quantizada']}",
                             f"{r['original']} $\\to$ {r['quantizada']}", 'sim' if r['genuino'] == 'True' else 'não',
                             sci(r['margem_original']),
                             sci(max(r['dif_original'], r['dif_quantizada'], key=float)) if r['dif_original'] else '--']) + r' \\')
write('contraexemplos', lines)

# Pinned timing pass, if present.
tempos = root/'results/delta05-tempos.csv'
if tempos.exists():
    t = list(csv.DictReader(tempos.open()))
    configs = list(dict.fromkeys(r['config'] for r in t))
    lines = []
    for c in configs:
        ts = [float(r['tempo_s']) for r in t if r['config'] == c]
        base = {(r['case'], r['prop']): float(r['tempo_s']) for r in t if r['config'] == '8.5-d03'}
        ratio = [float(r['tempo_s']) / base[(r['case'], r['prop'])] for r in t if r['config'] == c and (r['case'], r['prop']) in base]
        lines.append(' & '.join([NAMES[c], str(len(ts)), num(sum(ts), 0), num(statistics.median(ts), 1),
                                 num(statistics.median(ratio), 2) if ratio else '--',
                                 f"{num(min(ratio), 2)}--{num(max(ratio), 2)}" if ratio else '--']) + r' \\')
    write('tempos', lines)
# Bisection of the releases on one quick harness (scripts/bisect_esbmc.py).
DATES = {'6.10': '06/2022', '7.0': '09/2022', '7.4': '10/2023', '7.11': '10/2025', '8.0': '01/2026',
         '8.3': '05/2026', '8.4': '07/2026', '8.5': '08/2026', '8.6': '10/2026'}  # GitHub releases, published_at
bis = root/'results/delta05-bisseccao.csv'
if bis.exists():
    b = list(csv.DictReader(bis.open()))

    def outcome(r):
        res = r['resultado'].split(' (')[0]
        if res in ('SUCESSO', 'FALHA'):
            return f"{res.lower()}, {num(r['tempo_s'], 1)}~s, {r['mem_mib']}~MiB"
        if res == 'MEM':
            return f"memória (> 4~GiB em {num(r['parede_s'], 0)}~s)"
        return {'ERRO': '\\code{irep2_cast_error}', 'TO': 'TO'}.get(res, res)
    lines = []
    for v in DATES:
        a = next(r for r in b if r['versao'] == v and r['opcoes'] == 'artefato')
        k = next(r for r in b if r['versao'] == v and r['opcoes'] == 'artefato+boolector')
        solver = a['solver'] or ('--' if 'irep2' in a['resultado'] else '?')
        lines.append(' & '.join([v, DATES[v], solver.replace(' ', '~'), outcome(a), outcome(k)]) + r' \\')
    write('bisseccao', lines)

# CEG4N runs with r=0.05: delta 03 (ESBMC 8.5.0, one top-1 claim) against delta 05 (8.6.0, pairs, --multi-property).
import json, sys
sys.path.insert(0, str(root/'scripts'))
import summarize_table1 as t1
import falsify
lines = []
for m in ['iris_4x2', 'iris_10x2', 'iris_15x2']:
    for label, name in [(f't1-esbmc-{m}-r005', '8.5.0, top-1'), (f't1-esbmc-{m}-r005-v86-pares-mp', '8.6.0, pares, MP')]:
        result, stats = t1.load_run(label)
        if stats is None:
            continue
        hist = [json.loads(h.read_text()) for h in t1.run_dir(label).glob('upstream-output/history-*/*.json')]
        bits = stats['bits_sequences'][-1] if stats['bits_sequences'][-1] else next(
            (h['bits_sequence'] for h in sorted(hist, key=lambda h: -h['iteration']) if h['bits_sequence']), [])
        status = t1.classify(stats, result)
        status += '*' if t1.discarded_in_last_iteration(label, stats) else ''
        valid = sum(len(h['valid_counter_examples']) for h in hist)
        invalid = sum(len(h['invalid_counter_examples']) for h in hist)
        refuted = falsify.refuted(m, bits, 0.05) if bits and status != 'QF' else None
        lines.append(' & '.join([model(m) if name.startswith('8.5') else '', name, status, str(t1.iterations(stats)),
                                 '[' + ','.join(map(str, bits)) + ']' + ('$^b$' if not stats['bits_sequences'][-1] else ''),
                                 str(valid), str(invalid), num(result['duration_seconds'] / 60, 0),
                                 '--' if refuted is None else ', '.join(sorted(refuted)) or 'não']) + r' \\')
write('ceg4n', lines)
print('tabelas em', out.relative_to(root))
