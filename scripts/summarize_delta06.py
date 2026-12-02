#!/usr/bin/env python3
"""Delta 06: summary of the CEG4N runs of scripts/run_delta06.py.

Reads each run's record, upstream statistics and the 'D06 {json}' lines of its log, and writes
  results/delta06-execucoes.csv    one row per run: status, bits, iterations, ESBMC calls, witnesses, time
  results/delta06-testemunhas.csv  one row per witness or float32 search, with the original network's margin
A success whose last iteration left a property inconclusive is marked with '*' (with one witness per property
this is upstream's S*: a spurious counterexample discarded). Every success is also checked independently with
scripts/falsify.py on the boxes of r=0.05; refuted properties are listed."""
import csv, json, os, pathlib

import numpy as np

import falsify
from run_delta06 import label, runs
from summarize_table1 import classify, iterations

root = pathlib.Path(__file__).resolve().parents[1]
# CEG4N_DOCS=<dir>: baseline of another machine; write there and read only runs/ (no fallback to evidence/).
DOCS = root/os.environ.get('CEG4N_DOCS', 'results')


def run_dir(name):
    for base in ((root/'runs',) if 'CEG4N_DOCS' in os.environ else (root/'runs', root/'evidence/delta06')):
        if (base/name).exists():
            return base/name
    return root/'runs'/name


def events(out):
    """D06 records of a log, each with the CEG4N iteration (0-based) it belongs to."""
    it, found = -1, []
    for line in (out/'terminal.log').read_text(errors='replace').splitlines():
        if line.startswith('Busca '):
            it += 1
        elif line.startswith('D06 '):
            found.append(dict(json.loads(line[4:]), it=it))
    return found


def margin(model, x):
    o = falsify.original(model, np.float32(x)[None])[0]
    top = np.sort(o)[-2:]
    return float(top[1] - top[0])


def main():
    rows, witnesses = [], []
    for model, version, mode in runs():
        name = label(model, version, mode)
        out = run_dir(name)
        if not (out/'result.json').exists():
            continue
        result = json.loads((out/'result.json').read_text())
        found = sorted(out.glob('upstream-output/stats-*/*.json'))
        stats = json.loads(found[0].read_text()) if found else None
        status = classify(stats, result)
        bits = stats['bits_sequences'][-1] if stats and stats['bits_sequences'][-1] else (
            stats['bits_sequences'][-2] if stats and len(stats['bits_sequences']) > 1 else [])
        ev = events(out)
        last = max((e['it'] for e in ev), default=-1)
        calls = {(e['it'], e['prop'], e['k']): e['s'] for e in ev if e['evento'] in ('testemunha', 'sucesso', 'limite', 'falha')}
        props = [e for e in ev if e['evento'] == 'propriedade']
        inconclusive_last = [e['prop'] for e in props if e['it'] == last and e['resultado'] == 'inconclusiva']
        wit = [e for e in ev if e['evento'] == 'testemunha']
        search = [e for e in ev if e['evento'] == 'busca']
        refuted = sorted(falsify.refuted(model, bits, 0.05)) if status == 'S' else []
        rows.append(dict(
            rede=model, versao=version, modo=mode, rotulo=name,
            status=status + ('*' if status == 'S' and inconclusive_last else ''),
            bits=' '.join(map(str, bits)) if status != 'QF' else '', bits_ultimos=' '.join(map(str, bits)),
            iteracoes=iterations(stats) or '', duracao_s=result['duration_seconds'],
            chamadas_esbmc=len(calls), tempo_esbmc_s=round(sum(calls.values()), 1),
            testemunhas=len(wit), genuinas=sum(e['genuina'] for e in wit), espurias=sum(not e['genuina'] for e in wit),
            buscas=len(search), buscas_com_ponto=sum(e['genuina'] for e in search),
            inconclusivas=sum(e['resultado'] == 'inconclusiva' for e in props),
            verificadas_fora_das_exclusoes=sum(e['resultado'] == 'verificada_fora_das_exclusoes' for e in props),
            inconclusivas_ultima=' '.join(inconclusive_last), refutadas=' '.join(refuted)))
        for e in wit + search:
            if e.get('x') is None:
                continue
            same = [w for w in wit if (w['it'], w['prop']) == (e['it'], e['prop']) and w is not e
                    and (e['evento'] == 'busca' or w['k'] < e['k'])]
            dist = min((float(np.abs(np.float32(w['x']) - np.float32(e['x'])).max()) for w in same), default=None)
            witnesses.append(dict(rotulo=name, rede=model, versao=version, modo=mode, iteracao=e['it'], prop=e['prop'],
                                  k=e['k'], evento=e['evento'], s=e['s'], genuina=e['genuina'],
                                  esbmc_original=(e.get('esbmc') or [None, None])[0],
                                  esbmc_quantizada=(e.get('esbmc') or [None, None])[1],
                                  margem_original=f"{margin(model, e['x']):.3g}",
                                  dist_anteriores='' if dist is None else f'{dist:.3g}',
                                  x=' '.join(f'{v:.9g}' for v in e['x'])))
    for path, data in [(DOCS/'delta06-execucoes.csv', rows), (DOCS/'delta06-testemunhas.csv', witnesses)]:
        if not data:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
        print(path.relative_to(root), len(data), 'linhas')
    for r in rows:
        print(f"{r['rede']:9} {r['versao']:4} {r['modo']:3} {r['status']:6} [{r['bits_ultimos']}] it={r['iteracoes']} "
              f"chamadas={r['chamadas_esbmc']} test={r['testemunhas']} (gen {r['genuinas']}, esp {r['espurias']}) "
              f"buscas={r['buscas_com_ponto']}/{r['buscas']} inc={r['inconclusivas']} {r['duracao_s']:.0f} s refutadas={r['refutadas']}")


if __name__ == '__main__':
    main()
