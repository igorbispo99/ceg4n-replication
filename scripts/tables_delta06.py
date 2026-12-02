#!/usr/bin/env python3
"""LaTeX table rows of the delta 06 report, into seminar/latex/tabelas-d06/, from
  results/delta06-caixas.csv, results/delta06-caixas-pontos.csv  the witness loop on the fixed boundary boxes
  results/delta06-execucoes.csv                               the full CEG4N runs (scripts/summarize_delta06.py)
  results/delta06-lado-a-lado.csv, results/delta06-tempos.csv    ESBMC 6.10 and 8.6.0 with the same options"""
import collections, csv, pathlib, statistics

root = pathlib.Path(__file__).resolve().parents[1]
out = root/'seminar/latex/tabelas-d06'
out.mkdir(parents=True, exist_ok=True)
read = lambda name: list(csv.DictReader((root/'results'/name).open())) if (root/'results'/name).exists() else []
model = lambda m: '\\code{' + m + '}'
num = lambda v, d=1: f'{float(v):.{d}f}'.replace('.', '{,}')
bits = lambda b: '[' + ','.join(b.replace(',', ' ').split()) + ']'
VERSION = {'8.6': '8.6.0', '6.10': '6.10'}
MODE = {'w1': '1', 'w8': '8', 'w8b': '8 + busca'}
RESULT = {'contraexemplo': 'contraexemplo', 'inconclusiva': 'inconclusiva', 'limite': 'TO',
          'verificada': 'verificada', 'verificada_fora_das_exclusoes': 'verif.\\ fora das excl.', 'falha': 'falha'}


def sci(v):
    m, e = f'{float(v):.1e}'.split('e')
    return f"${m.replace('.', '{,}')}\\cdot 10^{{{int(e)}}}$"


def write(name, lines):
    (out/f'{name}.tex').write_text('\n'.join(lines) + '\n')
    print(f'{name}.tex', len(lines), 'linhas')


# The loop on the fixed boundary boxes: one row per (box, version, mode).
boxes = read('delta06-caixas.csv')
lines, last = [], None
for r in boxes:
    head = (r['rede'], r['bits'])
    if last and last != head:
        lines.append('\\addlinespace[2pt]')
    label = [model(r['rede']), bits(r['bits'])] if head != last else ['', '']
    last = head
    lines.append(' & '.join(label + [VERSION[r['versao']], MODE[r['modo']], RESULT[r['resultado']], r['chamadas'],
                                     r['espurias'], r['genuinas'], r['busca_achou'],
                                     num(r['tempo_esbmc_s'], 0), r['mem_max_mib'] or '--']) + r' \\')
write('caixas', lines)

# Every point of the loops on the iris_4x2 boxes: the witnesses of mode w8 (mode w8b starts from the same first
# witness, the solver being deterministic) and the points found by the float32 search in mode w8b.
points = read('delta06-caixas-pontos.csv')
lines, last = [], None
for p in points:
    if not p['caso'].startswith('iris_4x2') or (p['modo'], p['evento']) not in (('w8', 'testemunha'), ('w8b', 'busca')):
        continue
    head = (p['caso'], p['versao'])
    if last and last != head:
        lines.append('\\addlinespace[2pt]')
    label = [bits(p['caso'].split('-b')[1].replace('_', ' ')), VERSION[p['versao']]] if head != last else ['', '']
    last = head
    esbmc = p['esbmc'].split()
    lines.append(' & '.join(label + [p['k'] if p['evento'] == 'testemunha' else f"{p['k']}, busca",
                                     num(p['s'], 0 if float(p['s']) >= 1 else 2),
                                     f'{esbmc[0]} $\\to$ {esbmc[1]}' if esbmc else '--',
                                     'sim' if p['genuino'] == 'True' else 'não', sci(p['margem_original']),
                                     sci(p['dist']) if p['dist'] else '--']) + r' \\')
write('pontos', lines)

# Full CEG4N runs with r=0.05.
ORDER = {'iris_4x2': 0, 'iris_10x2': 1, 'iris_15x2': 2, '8.6': 0, '6.10': 1, 'w1': 0, 'w8': 1, 'w8b': 2}
runs = sorted(read('delta06-execucoes.csv'), key=lambda r: (ORDER[r['rede']], ORDER[r['versao']], ORDER[r['modo']]))
lines, last = [], None
for r in runs:
    if last and last != r['rede']:
        lines.append('\\addlinespace[2pt]')
    first = r['rede'] != last
    last = r['rede']
    lines.append(' & '.join([model(r['rede']) if first else '', VERSION[r['versao']], MODE[r['modo']], r['status'],
                             r['iteracoes'], bits(r['bits_ultimos']) if r['bits_ultimos'] else '--', r['chamadas_esbmc'],
                             r['genuinas'], r['espurias'],
                             f"{r['buscas_com_ponto']}/{r['buscas']}" if int(r['buscas']) else '--',
                             r['inconclusivas'], num(float(r['duracao_s']) / 60, 0),
                             r['refutadas'] or ('--' if r['status'] in ('QF', 'TO') else 'não')]) + r' \\')
write('ceg4n', lines)

# ESBMC 6.10 against 8.6.0 on the same programs (delta 05 harness, bits of the reproduction and of the paper).
NAMES = {'6.10-artigo': '6.10, artefato', '6.10-d03': '6.10, delta 03', '8.6-d03': '8.6.0, delta 03'}
side = read('delta06-lado-a-lado.csv')
if side:
    by = {(r['case'], r['prop'], r['config']): r for r in side}
    keys = list(dict.fromkeys((r['case'], r['prop']) for r in side))
    common = {k for k in keys if all(by.get(k + (c,), {}).get('veredito') in ('SUCESSO', 'FALHA') for c in NAMES)}
    lines = []
    for c in NAMES:
        rs = [r for r in side if r['config'] == c]
        n = collections.Counter(r['veredito'] for r in rs)
        done = [float(r['tempo_s']) for r in rs if (r['case'], r['prop']) in common]
        ce, gen = sum(int(r['contraexemplos']) for r in rs), sum(int(r['genuinos']) for r in rs)
        lines.append(' & '.join([NAMES[c], str(len(rs)), str(n['SUCESSO']), f"{n['FALHA']} ({gen} gen.)", str(n['TO']),
                                 num(sum(done) / 60, 1), num(statistics.median(done), 1),
                                 str(max(int(r['mem_mib']) for r in rs if r['mem_mib']))]) + r' \\')
    write('lado', lines)
    (out/'lado-comuns.tex').write_text(str(len(common)))

tempos = read('delta06-tempos.csv')
if tempos:
    base = {(r['case'], r['prop']): float(r['tempo_s']) for r in tempos if r['config'] == '6.10-d03'}
    lines = []
    for c in NAMES:
        ts = [float(r['tempo_s']) for r in tempos if r['config'] == c]
        ratio = [float(r['tempo_s']) / base[(r['case'], r['prop'])] for r in tempos
                 if r['config'] == c and (r['case'], r['prop']) in base]
        mem = max(int(r['mem_mib']) for r in tempos if r['config'] == c and r['mem_mib'])
        lines.append(' & '.join([NAMES[c], str(len(ts)), num(sum(ts), 0), num(statistics.median(ts), 1),
                                 num(statistics.median(ratio), 2), f'{num(min(ratio), 2)}--{num(max(ratio), 2)}',
                                 str(mem)]) + r' \\')
    write('tempos', lines)
print('tabelas em', out.relative_to(root))
