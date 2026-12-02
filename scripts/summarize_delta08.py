#!/usr/bin/env python3
"""Delta 08: spurious ESBMC witnesses per network and radius, over the full CEG4N runs already recorded.

No new verification is run. Each run's terminal.log gives one record per witness:
  - runs of deltas 06 and 07: the 'D06 {json}' lines ('evento': 'testemunha', field 'genuina');
  - earlier runs: upstream's '[Valid counterexample]' / '[Invalid counterexample]' lines (one witness per call).
The float32 search of the w8b mode is not an ESBMC witness and is counted apart.
Output: results/delta08-espurias-execucoes.csv (one row per run), results/delta08-espurias.csv (per battery,
network and radius) and, kept apart, results/delta08-espurias-caixas.csv (isolated calls on fixed bits, from the
CSVs of deltas 05 and 06). Delta 07 is read from runs/ (not versioned); without it the script stops."""
import collections, csv, json, pathlib, re

from summarize_table1 import classify

root = pathlib.Path(__file__).resolve().parents[1]
MODELS = ['iris_4x2', 'iris_10x2', 'iris_15x2']
RADII = ['001', '003', '005']
# battery -> (directory, run labels). Interrupted, parser-bug, out-of-memory and greedy-v1 runs are left out.
BATTERIES = {
    'd03': ('evidence/table1', [f't1-esbmc-{m}-r{r}' for m in MODELS for r in RADII]),
    'd04-gulosa': ('evidence/delta04', [f't1-esbmc-{m}-r{r}-greedy' for m in MODELS for r in RADII]),
    'd05-pares': ('evidence/delta05', [f't1-esbmc-{m}-r005-v86-pares-mp' for m in MODELS]),
    'd06': ('evidence/delta06', [f'd06-esbmc-{m}-r005-{v}-{w}' for m in MODELS for v in ('v86', 'v610')
                                 for w in ('w1', 'w8', 'w8b')]),
    'd07': ('runs', [f'd07-esbmc-{m}-r005-v87-{w}' for m in MODELS for w in ('w1', 'ia-w1', 'ia-w8', 'ia-w8b')]),
}
VERIFYING = re.compile(r'^Verifying property: (\S+)')
UPSTREAM = re.compile(r'^\[(Valid|Invalid) counterexample\]')


def witnesses(log):
    """(iteration, property, genuine) per ESBMC witness, plus the last iteration number (0-based)."""
    lines = log.read_text(errors='replace').splitlines()
    d06 = any(line.startswith('D06 ') for line in lines)
    it, prop, found = -1, None, []
    for line in lines:
        if line.startswith(('Busca ', 'Bits found:')) and not (d06 and line.startswith('Bits found:')):
            it += 1
        elif m := VERIFYING.match(line):
            prop = m[1]
        elif d06 and line.startswith('D06 '):
            e = json.loads(line[4:])
            if e['evento'] == 'testemunha':
                found.append((it, e['prop'], bool(e['genuina'])))
        elif not d06 and (m := UPSTREAM.match(line)):
            found.append((it, prop, m[1] == 'Valid'))
    return found, it


def summarize(battery, base, name):
    out = root/base/name
    if not (out/'result.json').exists():
        raise SystemExit(f'sem registro: {out}')
    result = json.loads((out/'result.json').read_text())
    stats_files = sorted(out.glob('upstream-output/stats-*/*.json'))
    stats = json.loads(stats_files[0].read_text()) if stats_files else None
    found, last = witnesses(out/'terminal.log')
    spurious = [w for w in found if not w[2]]
    model = next(m for m in MODELS if f'-{m}-' in name)
    r = '0.' + re.search(r'-r(\d{3})', name)[1][1:]
    status = classify(stats, result)
    last_spurious = sorted({p for i, p, _ in spurious if i == last})
    return dict(bateria=battery, rede=model, r=r, rotulo=name, status=status, testemunhas=len(found),
                genuinas=len(found) - len(spurious), espurias=len(spurious),
                props_espurias=' '.join(sorted({p for _, p, _ in spurious})),
                iteracoes_com_espuria=' '.join(map(str, sorted({i + 1 for i, _, _ in spurious}))),
                espuria_na_ultima=' '.join(last_spurious))


def aggregate(rows):
    groups = collections.defaultdict(list)
    for row in rows:
        groups[row['bateria'], row['rede'], row['r']].append(row)
    return [dict(bateria=b, rede=m, r=r, execucoes=len(g),
                 execucoes_com_espuria=sum(x['espurias'] > 0 for x in g),
                 testemunhas=sum(x['testemunhas'] for x in g), espurias=sum(x['espurias'] for x in g))
            for (b, m, r), g in groups.items()]


def boxes():
    """Isolated calls on fixed bits (not CEG4N runs): witnesses reported and spurious, per source, network, radius."""
    out = []
    for source, name in [('grade-d05', 'delta05-versoes.csv'), ('lado-a-lado-d06', 'delta06-lado-a-lado.csv')]:
        groups = collections.defaultdict(list)
        for x in csv.DictReader((root/'results'/name).open()):
            groups[x['model'], x['r']].append(x)
        for (m, r), g in sorted(groups.items()):
            n = sum(int(x['contraexemplos'] or 0) for x in g)
            out.append(dict(fonte=source, rede=m, r=r, chamadas=len(g),
                            sem_veredito=sum(x['veredito'] in ('TO', 'ERRO') for x in g),
                            testemunhas=n, espurias=n - sum(int(x['genuinos'] or 0) for x in g)))
    groups = collections.defaultdict(list)
    for x in csv.DictReader((root/'results/delta06-caixas.csv').open()):
        groups[x['rede']].append(x)
    for m, g in sorted(groups.items()):
        spurious = sum(int(x['espurias']) for x in g)
        out.append(dict(fonte='ciclo-fronteira-d06', rede=m, r='0.05', chamadas=sum(int(x['chamadas']) for x in g),
                        sem_veredito=sum(x['resultado'] == 'limite' for x in g),
                        testemunhas=spurious + sum(int(x['genuinas']) for x in g), espurias=spurious))
    return out


def write(path, data):
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]))
        w.writeheader()
        w.writerows(data)
    print(path.relative_to(root), len(data), 'linhas')


def main():
    rows = [summarize(b, base, name) for b, (base, names) in BATTERIES.items() for name in names]
    write(root/'results/delta08-espurias-execucoes.csv', rows)
    write(root/'results/delta08-espurias.csv', aggregate(rows))
    write(root/'results/delta08-espurias-caixas.csv', boxes())
    for r in RADII:
        for m in MODELS:
            g = [x for x in rows if x['rede'] == m and x['r'] == f'0.{r[1:]}']
            print(f"r={g[0]['r']} {m:9} execucoes={len(g):2} com_espuria={sum(x['espurias'] > 0 for x in g):2} "
                  f"testemunhas={sum(x['testemunhas'] for x in g):3} espurias={sum(x['espurias'] for x in g):2}")
    print('total', len(rows), sum(x['testemunhas'] for x in rows), sum(x['espurias'] for x in rows))
    for x in rows:
        if x['espurias']:
            print(x['bateria'], x['rotulo'], x['status'], x['testemunhas'], x['espurias'], x['props_espurias'],
                  'it', x['iteracoes_com_espuria'], 'ultima', x['espuria_na_ultima'] or '-')


if __name__ == '__main__':
    main()
