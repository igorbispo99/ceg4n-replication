#!/usr/bin/env python3
"""Delta 07: summary of the CEG4N runs with ESBMC 8.7 (the version that fixes esbmc/esbmc#10774).

Same columns as scripts/summarize_delta06.py plus 'interval_analysis' (the artifact's own '--interval-analysis
--fixedbv' when yes). Runs, all with r=0.05, weighted objective, seed 7777, --boolector:
  d07-esbmc-<rede>-r005-v87-w1       one witness, without --interval-analysis (control)
  d07-esbmc-<rede>-r005-v87-ia-w1    one witness, with --interval-analysis
  d07-esbmc-<rede>-r005-v87-ia-w8    up to 8 witnesses per property, with --interval-analysis
  d07-esbmc-<rede>-r005-v87-ia-w8b   w8 plus the float32 search in the excluded ball
Output: results/delta07-execucoes.csv and results/delta07-testemunhas.csv (or $CEG4N_DOCS/...).
"""
import csv, json, os, pathlib, sys

root = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'scripts'))
import numpy as np
import falsify
import summarize_delta06 as d06
from summarize_table1 import classify, iterations

DOCS = root/os.environ.get('CEG4N_DOCS', 'results')
MODELS = ['iris_4x2', 'iris_10x2', 'iris_15x2']
CONFIGS = [('w1', 'nao', 'v87-w1'), ('w1', 'sim', 'v87-ia-w1'), ('w8', 'sim', 'v87-ia-w8'), ('w8b', 'sim', 'v87-ia-w8b')]


def main():
    rows, witnesses = [], []
    for model in MODELS:
        for mode, ia, suffix in CONFIGS:
            name = f'd07-esbmc-{model}-r005-{suffix}'
            out = root/'runs'/name
            if not (out/'result.json').exists():
                continue
            result = json.loads((out/'result.json').read_text())
            found = sorted(out.glob('upstream-output/stats-*/*.json'))
            stats = json.loads(found[0].read_text()) if found else None
            status = classify(stats, result)
            bits = stats['bits_sequences'][-1] if stats and stats['bits_sequences'][-1] else (
                stats['bits_sequences'][-2] if stats and len(stats['bits_sequences']) > 1 else [])
            ev = d06.events(out)
            last = max((e['it'] for e in ev), default=-1)
            calls = {(e['it'], e['prop'], e['k']): e['s'] for e in ev if e['evento'] in ('testemunha', 'sucesso', 'limite', 'falha')}
            props = [e for e in ev if e['evento'] == 'propriedade']
            inconclusive_last = [e['prop'] for e in props if e['it'] == last and e['resultado'] == 'inconclusiva']
            wit = [e for e in ev if e['evento'] == 'testemunha']
            search = [e for e in ev if e['evento'] == 'busca']
            refuted = sorted(falsify.refuted(model, bits, 0.05)) if status == 'S' else []
            rows.append(dict(
                rede=model, versao='8.7', modo=mode, interval_analysis=ia, rotulo=name,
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
                witnesses.append(dict(rotulo=name, rede=model, versao='8.7', modo=mode, interval_analysis=ia,
                                      iteracao=e['it'], prop=e['prop'], k=e['k'], evento=e['evento'], s=e['s'],
                                      genuina=e['genuina'], margem_original=f"{d06.margin(model, e['x']):.3g}",
                                      dist_anteriores='' if dist is None else f'{dist:.3g}',
                                      x=' '.join(f'{v:.9g}' for v in e['x'])))
    for path, data in [(DOCS/'delta07-execucoes.csv', rows), (DOCS/'delta07-testemunhas.csv', witnesses)]:
        if not data:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
        print(path.relative_to(root), len(data), 'linhas')
    for r in rows:
        print(f"{r['rede']:9} {r['modo']:3} IA={r['interval_analysis']:3} {r['status']:5} [{r['bits_ultimos']}] it={r['iteracoes']} "
              f"chamadas={r['chamadas_esbmc']} test={r['testemunhas']} (gen {r['genuinas']}, esp {r['espurias']}) "
              f"buscas={r['buscas_com_ponto']}/{r['buscas']} inc={r['inconclusivas']} esbmc={r['tempo_esbmc_s']:.0f}s "
              f"total={r['duracao_s']:.0f}s refutadas={r['refutadas']}")


if __name__ == '__main__':
    main()
