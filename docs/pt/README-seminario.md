> **Archived Portuguese seminar README** (original, kept for the per-delta command lines). The English entry point is the [top-level README](../../README.md); the commands are also summarised in [REPRODUCING](../REPRODUCING.md).

# Seminário CEG4N

Igor Bispo · PGENE601/PPGINF554 · 2026.

Reprodução do CEG4N (Matos Jr. et al., IEEE TCAD 2024), quantização de redes neurais guiada por contraexemplos, a partir do artefato dos autores (Zenodo 7126601 v2). A proposta e os artigos estão na raiz.

| Delta | Conteúdo | Relatório |
|---|---|---|
| 01 | ambiente isolado e smoke test com NNEquiv | [PDF](../../seminar/pdf/delta-01-ceg4n.pdf), [DOCX](../../seminar/docx/delta-01-ceg4n.docx) |
| 02 | via ESBMC funcionando (onnx2c local, ajustes ao ESBMC 8.5.0) | [PDF](../../seminar/pdf/delta-02-ceg4n.pdf) |
| 03 | Tabela I do artigo (Iris) reproduzida, 18/18 execuções, e suíte de 41 testes | [PDF](../../seminar/pdf/delta-03-ceg4n.pdf) |
| 04 | busca gulosa contra o NSGA-II, sementes, refutação dos sucessos com r=0,05 e suíte de 344 testes | [PDF](../../seminar/pdf/delta-04-ceg4n.pdf) |
| 05 | ESBMC 6.10/7.0/8.5/8.6 na Tabela I, bissecção do comando do artefato, `--multi-property` no CEG4N, causa dos contraexemplos espúrios e suíte de 373 testes | [PDF](../../seminar/pdf/delta-05-ceg4n.pdf) |
| 06 | relato do `irep2_cast_error` ([esbmc/esbmc#10774](https://github.com/esbmc/esbmc/issues/10774)), várias testemunhas por propriedade no CEG4N (exclusão da vizinhança das espúrias e busca em float32) e suíte de 378 testes | [PDF](../../seminar/pdf/delta-06-ceg4n.pdf) |
| 07 | `irep2_cast_error` ([esbmc/esbmc#10774](https://github.com/esbmc/esbmc/issues/10774)) corrigido no ESBMC 8.7; 12 execuções do CEG4N com 1, 8 e 8 + busca em float32 (com `--interval-analysis`), em que o ciclo troca o S* de `iris_10x2` por QF; `--all-witnesses` com Boolector aborta ([esbmc/esbmc#10913](https://github.com/esbmc/esbmc/issues/10913)) | [PDF](../../seminar/pdf/delta-07-ceg4n.pdf), [notas](delta07-correcao-esbmc-10774.md), [apresentação](../../seminar/pdf/seminario-delta-07.pdf) |
| 08 | Testemunhas espúrias por rede e raio em 51 execuções completas já registradas: 7 de 280, todas na 2.05 com r=0,05; os 4 sucessos declarados nesse raio vieram depois de descartar uma delas | [PDF](../../seminar/pdf/delta-08-ceg4n.pdf), [CSV](../../results/delta08-espurias.csv), [por execução](../../results/delta08-espurias-execucoes.csv), [chamadas isoladas](../../results/delta08-espurias-caixas.csv) |

Apresentações: [deltas 01–04](../../seminar/pdf/seminario-deltas-01-04.pdf), [delta 05](../../seminar/pdf/seminario-delta-05.pdf), [delta 06](../../seminar/pdf/seminario-delta-06.pdf) e [delta 07](../../seminar/pdf/seminario-delta-07.pdf).

## Seminário final (01/12/2026)

Slides: [PDF](../../seminar/pdf/seminario-final.pdf) ([fonte](../../seminar/latex/seminario-final.tex), tema Berkeley com a paleta da UFAM), 14 quadros principais e 2 de reserva, para 12 min + 3 de perguntas.

Resultados agregados dos deltas 01–08:

| Pergunta | Resultado | Delta |
|---|---|---|
| Q1. O artefato se reproduz? | Tabela I do Iris: 18/18 execuções, status igual em 16, bits iguais em 12; NSGA-II quase insensível à semente (11 sementes) | 03, 04 |
| Q2. Os sucessos são corretos? | A caixa 2.05 (r=0,05) contém a fronteira de decisão: todo sucesso nesse raio é refutado em float32, inclusive 5 do artigo | 04, 05 |
| Q3. De onde vêm as testemunhas espúrias? | Ponto fixo com 16 bits fracionários × float32 (diferença de 1,6–6,5e-4). Em 51 execuções completas, 7 de 280 testemunhas são espúrias, todas na 2.05 com r=0,05; os 4 sucessos nesse raio vêm de descartar uma delas (S*). O ciclo de várias testemunhas com busca em float32 encontra contraexemplo genuíno nas 4 caixas de fronteira e troca o S* de `iris_10x2` por QF (sementes 7777 e 2, em série) | 05–08 |
| Q4. Versões novas do ESBMC mudam algo? | 6.10 e 8.6 com as mesmas opções: mesmos vereditos, 8.6 11% mais rápida; a partir da 8.3 é preciso fixar `--boolector`; o comando do artigo aborta na 8.5–8.6 com `irep2_cast_error` ([#10774](https://github.com/esbmc/esbmc/issues/10774)), corrigido na 8.7; `--all-witnesses` com Boolector abortava ([#10913](https://github.com/esbmc/esbmc/issues/10913)); na 8.8 o programa mínimo funciona, mas o harness do CEG4N aborta: o `--all-witnesses` falha, com qualquer solver, em vetor 2D lido com índice simbólico ([notas](../../evidence/final-serial/all-witnesses-8.8/LEIA.md), [esbmc/esbmc#11249](https://github.com/esbmc/esbmc/issues/11249)) | 05–07, final |

Repetição em série pedida na semana 12 (`iris_10x2`, r=0,05, ESBMC 8.7, uma execução por vez, sementes 7777, 1 e 2; `bash scripts/run_final_serial.sh`, resumo com `.venv/bin/python scripts/summarize_final_serial.py` em [results/final-serial.csv](../../results/final-serial.csv), cópia compacta em `evidence/final-serial/`):

| Semente | 1 testemunha (`w1`) | até 8 + busca em float32 (`w8b`) |
|---|---|---|
| 7777 | S* em [12,12,12] | QF |
| 1 | QF, sem espúria | QF, sem espúria |
| 2 | S* em [12,12,12] | QF (2 espúrias, as duas refutadas pela busca) |

Nenhuma chamada atingiu o limite (a mais longa levou 826 s de 1200 s). Sempre que a testemunha espúria aparece, o artefato declara um sucesso falso e o ciclo o troca por QF; na semente 1 a trajetória não passa por espúria.

Direcionamentos para a apresentação:

- Fio condutor: reproduzir → desconfiar dos sucessos → explicar as espúrias → corrigir o ciclo → registrar os defeitos do ESBMC.
- Separar as caixas de fronteira (chamadas isoladas com bits fixos) das execuções completas do CEG4N, e citar versão, semente, limite e timeouts em cada resultado.
- Apresentar o S*→QF como resultado de `iris_10x2` em série: ocorre nas 2 de 3 sementes em que surge a espúria, sem generalizar para outras redes.
- Desafios em aberto: busca gulosa × NSGA-II numa rede maior (NNEquiv cai com segfault no GLPK em `mnist_64_10x2` no macOS), margem mínima × iterações e o novo defeito do `--all-witnesses` na 8.8 ([esbmc/esbmc#11249](https://github.com/esbmc/esbmc/issues/11249)).
- Depois de 01/12: artigo de até 10 páginas em duas colunas e slides até 08/12; enviar aos autores a [nota técnica sobre a caixa 2.05](../../seminar/pdf/technical-note-205.pdf) (rascunho em inglês, pedido no Classroom em 27/11).

Estado atual e próximos passos: [docs/pt/retomada.md](retomada.md). Origem do artefato: [docs/pt/fontes.md](fontes.md). Detalhes dos deltas 01 e 02: [docs/pt/reproducao.md](reproducao.md).

## Preparar uma máquina nova

Linux x86-64, sem `sudo`. Requisitos: `git`, `curl`, `unzip`, `cmake`, compilador C++, `python3` qualquer e [uv](https://docs.astral.sh/uv/) 0.13.1.

```bash
git clone https://github.com/igorbispo99/ceg4n-replication.git && cd ceg4n-replication
git config --local core.hooksPath .githooks   # obrigatório (ver AGENTS.md)
bash scripts/bootstrap.sh       # Python 3.9.25, dependências fixadas, artefato do Zenodo, pytest
bash scripts/install_tools.sh   # ESBMC 8.5.0 e Tectonic 0.17.0 em .tools/bin, com SHA256 conferido
bash scripts/build_onnx2c.sh    # Protobuf 21.12 + onnx2c 271d0e5 em .tools/bin (~10 min)
.venv/bin/python -m pytest tests                  # esperado: 365 passed, 13 skipped (~13 s)
.venv/bin/python -m pytest tests --slow           # inclui as 13 reexecuções do CEG4N/ESBMC (~4,5 min)
.venv/bin/python scripts/summarize_table1.py      # esperado: 18/18, status 16, bits 12
```

Ambientes, caches, ferramentas e o código baixado (`.venv`, `.runtime`, `.cache`, `.tools`, `vendor/`) e a pasta de trabalho `runs/` ficam fora do Git. Os scripts colocam `.tools/bin` no `PATH` dos processos que lançam, então não é preciso instalar nada no sistema. Sem `runs/`, os resumos e os testes de reexecução leem as execuções versionadas em `evidence/table1/` (delta 03), `evidence/delta04/`, `evidence/delta05/` e `evidence/delta06/`.

## Reexecutar a Tabela I

```bash
.venv/bin/python scripts/run_table1.py --verifiers NNEQUIV          # segundos
systemd-run --user --scope -p MemoryMax=3G -p MemorySwapMax=0 \
  .venv/bin/python scripts/run_table1.py --verifiers ESBMC \
  --esbmc-encoding fixedbv --esbmc-solver boolector                 # ~2,5 h
.venv/bin/python scripts/summarize_table1.py
```

Configuração do delta 03: objetivo `weighted` (Eq. 14, 1000 gerações), semente 7777, 20 min por propriedade, ESBMC com `--fixedbv` e Boolector. A grade pode ser retomada: rótulos com `result.json` são pulados. Cada execução fica em `runs/t1-<verificador>-<rede>-r<raio>/`. Os ajustes ao ESBMC 8.5.0 estão em `scripts/ceg4n_compat.py` e são aplicados em memória; `vendor/` nunca é modificado.

O relatório é gerado com `bash scripts/build_latex.sh delta-03-ceg4n.tex`.

## Delta 04: busca gulosa e sementes

```bash
.venv/bin/python scripts/run_table1.py --verifiers NNEQUIV --search greedy   # segundos
.venv/bin/python scripts/run_table1.py --verifiers ESBMC --esbmc-encoding fixedbv \
  --esbmc-solver boolector --search greedy                                 # ~3,2 h
.venv/bin/python scripts/run_table1.py --verifiers NNEQUIV --suffix=-d04     # NSGA-II com tempo de busca
.venv/bin/python scripts/run_table1.py --verifiers NNEQUIV --seed 1          # ... até --seed 10
.venv/bin/python scripts/compare_searches_offline.py   # results/delta04-offline.csv
.venv/bin/python scripts/summarize_delta04.py          # results/delta04-buscas.csv e results/delta04-sementes.csv
.venv/bin/python scripts/tables_delta04.py             # seminar/latex/tabelas-d04/
bash scripts/build_latex.sh delta-04-ceg4n.tex
```

A busca gulosa está em `scripts/greedy_search.py`; `--search` e `--seed` valem também para `run_smoke.py`. Os rótulos ganham os sufixos `-greedy` e `-s<semente>`. As execuções com `-greedy-v1` são da primeira versão da busca (regra de platô `least-bad`), renomeadas à mão e mantidas como registro; a de `iris_10x2` com ESBMC e r=0,01 foi interrompida e não tem `result.json`. `scripts/falsify.py` procura contraexemplos aos bits finais por amostragem e bissecção, sem depender dos verificadores. `scripts/bench_memory.py` mede o pico de memória dos solvers e do CEG4N (resultados em `logs/membench-wsl-2026-11-02.jsonl`).

## Delta 05: versões do ESBMC e `--multi-property`

```bash
bash scripts/install_esbmc_versions.sh                     # ESBMC 6.10 a 8.6 em .tools/esbmc-<versão>/bin (~1,5 GB)
.venv/bin/python scripts/bisect_esbmc.py                   # results/delta05-bisseccao.csv (minutos)
.venv/bin/python scripts/compare_esbmc_versions.py gerar   # 36 programas C em runs/d05-versoes/harness
.venv/bin/python scripts/compare_esbmc_versions.py rodar --workers 6   # 324 chamadas, 17 h de chamadas, retomável
.venv/bin/python scripts/compare_esbmc_versions.py tempo --cpu 2       # raios 0,01 e 0,03, um núcleo fixo
.venv/bin/python scripts/compare_esbmc_versions.py resumir # results/delta05-versoes.csv e delta05-contraexemplos.csv
for m in iris_4x2 iris_10x2 iris_15x2; do
  systemd-run --user --scope -p MemoryMax=8G -p MemorySwapMax=0 \
    .venv/bin/python scripts/run_smoke.py --verifier ESBMC --benchmark $m --size 0.05 --objective weighted \
    --esbmc-encoding fixedbv --esbmc-solver boolector --esbmc-version 8.6 --multi-property --pairwise \
    --label t1-esbmc-$m-r005-v86-pares-mp --timeout 28800
done
.venv/bin/python scripts/archive_delta05.py                # cópia compacta em evidence/delta05/
.venv/bin/python scripts/tables_delta05.py                 # seminar/latex/tabelas-d05/
bash scripts/build_latex.sh delta-05-ceg4n.tex
```

Toda chamada ao ESBMC roda num *scope* do systemd com limite de memória: sem `--boolector`, as versões a partir da 8.3 usam o Bitwuzla, que passa de 27 GB nessas redes e, sem limite, leva o kernel a encerrar a sessão inteira. `--esbmc-version`, `--multi-property` e `--pairwise` valem para `run_smoke.py` e `run_table1.py`; `--pairwise` troca a asserção top-1 do programa do CEG4N por uma asserção por par de classes, e as duas opções ativam o leitor de vários contraexemplos e o ciclo de `scripts/ceg4n_compat.py`. As execuções interrompidas pela falta de memória ficaram em `runs/*-interrompida-oom` e não foram versionadas.

## Delta 06: várias testemunhas por propriedade

```bash
.venv/bin/python scripts/frontier_boxes.py rodar --parallel 8   # 20 ciclos na 2.05 com bits fixos (~3 h)
.venv/bin/python scripts/frontier_boxes.py resumir              # results/delta06-caixas.csv e delta06-caixas-pontos.csv
.venv/bin/python scripts/run_delta06.py --parallel 12           # CEG4N com r=0,05, 6.10 e 8.6, modos w1/w8/w8b
.venv/bin/python scripts/summarize_delta06.py                   # results/delta06-execucoes.csv e delta06-testemunhas.csv
.venv/bin/python scripts/side_by_side_esbmc.py rodar --cpus 10-21   # optional; default: all available cores   # 36 programas do delta 05, 6.10 e 8.6
.venv/bin/python scripts/side_by_side_esbmc.py tempo --cpu 2        # raios 0,01 e 0,03, um núcleo fixo
.venv/bin/python scripts/side_by_side_esbmc.py resumir              # results/delta06-lado-a-lado.csv e delta06-tempos.csv
.venv/bin/python scripts/archive_delta06.py                     # cópia compacta em evidence/delta06/
.venv/bin/python scripts/tables_delta06.py                      # seminar/latex/tabelas-d06/
bash scripts/build_latex.sh delta-06-ceg4n.tex
```

`--witnesses K` (em `run_smoke.py`) troca o ciclo do CEG4N por `witness_loop` de `scripts/ceg4n_compat.py`: até K chamadas do ESBMC por propriedade; depois de cada testemunha espúria, a bola L∞ de raio `--exclusion-radius` (padrão 2^-10) em torno dela é retirada da caixa com `__ESBMC_assume` e a propriedade é verificada de novo. `--search-near` procura antes, nessa bola, um ponto em que as redes discordem em float32. Cada passo fica numa linha `D06 {json}` do `terminal.log`. Com `--witnesses 1`, o ciclo é o do artefato. Todas as chamadas usam `--fixedbv --boolector` sem `--interval-analysis` por causa de esbmc/esbmc#10774. As execuções do CEG4N com a 6.10 em `iris_10x2` e `iris_15x2` foram interrompidas uma vez para liberar a CPU (ficaram em `runs/*-interrompida`, fora do Git) e repetidas depois com `--parallel 6`.
