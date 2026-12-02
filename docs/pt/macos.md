# macOS (Apple Silicon): preparo e baseline do delta 06

Máquina: MacBook com Apple M3 Max (16 núcleos, 64 GB), macOS 27, arm64. Data: 16 a 21/11/2026. O README descreve o preparo em Linux x86-64; este arquivo registra o que mudou aqui. Tudo fica em `.tools/`, `.runtime/`, `.venv/` e `.cache/` (fora do Git); nada foi instalado no sistema.

## Preparo (o que foi feito)

1. `uv` 0.13.1 (binário `aarch64-apple-darwin`) em `.tools/bin`; Python 3.9.25 em `.runtime/python`; `.venv` com `uv venv`.
2. `python scripts/fetch_artifact.py` (hashes conferidos pelo próprio script).
3. `cmake` e `ninja` por pip num venv separado (`.tools/cmake-venv`), com links em `.tools/bin`. O cmake 4.x exige `-DCMAKE_POLICY_VERSION_MINIMUM=3.5` para o Protobuf 21.12 e o onnx2c.
4. Protobuf 21.12 compilado em `.tools/protobuf-install` (passos do `scripts/build_onnx2c.sh`, com `-G Ninja` e `-j16`).
5. Dependências: `evidence/requirements-freeze.txt` sem o sufixo `+cpu`, com `ONNX_ML=1` e `CMAKE_ARGS` apontando para o Protobuf acima. O `onnx==1.12.0` não tem wheel arm64 e é compilado do código-fonte; os demais pacotes têm wheel. O `pip check` acusa "torch built for a different platform": a etiqueta do wheel do torch 1.11 está errada, o binário é arm64.
6. Shim `os.sched_getaffinity` (o macOS não tem) em `.venv/lib/python3.9/site-packages/macos_shim.py` e `.pth`, fora do Git. `scripts/fix_elf_stack.py` não se aplica.
7. `onnx2c` no commit `271d0e5` compilado com cmake e instalado em `.tools/bin`.
8. ESBMC (releases oficiais para macOS):
   - 8.5.0 e 8.6.0 (`esbmc-macos.zip`, arm64) estão ligados às bibliotecas do Homebrew (`/opt/homebrew/...`). Sem Homebrew, as bibliotecas vêm do micromamba (`libz3` 5.1, `mpfr`, `gmp`, `libboost`, `libllvm21` 21.1.8, `libclang-cpp21.1`, canal conda-forge, em `.tools/conda`), religadas ao binário com `install_name_tool -change` e reassinado com `codesign -f -s -`.
   - 6.10 (`ESBMC-Darwin.sh`, só o payload é extraído) é x86-64 sem dependências externas e roda sob o Rosetta.
9. Includes de cada versão (função `macos_esbmc_template` de `scripts/ceg4n_compat.py` e `platform_flags` de `scripts/compare_esbmc_versions.py`):
   - 8.x: `-I<clang resource dir>/include` (headers do clang das Command Line Tools). Não acrescentar o SDK: ele substitui os modelos de libc/libm do ESBMC e causa "divisão por zero" falsa.
   - 6.10: `-I<SDK>/usr/include -D_Float16=float` (o clang antigo não conhece `_Float16`).
10. Substitutos de Linux: `scripts/mac_time.py` no lugar de `/usr/bin/time -f '%e %M' -o`; sem `systemd-run` (limite de memória) nem `taskset` (fixação de núcleo). Por isso as medições "num núcleo fixo" do delta 06 (`side_by_side_esbmc.py tempo`) não se reproduzem aqui.

## Testes

`pytest tests`: 351 passam, 13 são pulados, 14 falham. Com `--slow`: 353 passam e 25 falham, 11 dessas de reexecução.

- 14 falhas (`test_discarded_counterexample_sits_on_a_decision_boundary`, todas `iris_10x2` r=0,05): o ONNX Runtime em arm64 desempata de outro modo um ponto com diferença de ~1e-6 entre as duas maiores saídas, e o CEG4N aceita o ponto em vez de descartá-lo.
- 11 falhas de reexecução: 10 por diferença de ~1e-8 em `original_model_loss` e `quantized_model_loss` (os testes exigem igualdade exata); 1 por bits diferentes, `iris_10x2` NNEquiv r=0,05 ([2,3,4] em vez de [3,2,4], a mesma causa).

## Tabela I

NNEquiv: 18/18 concluídas, estado igual ao do artigo em 16, bits iguais em 11 (12 no Linux; a diferença é `iris_10x2` r=0,05). Grade ESBMC com r=0,01 e 0,03: `iris_4x2` r=0,01 em 25,9 s e r=0,03 em 38,7 s (Linux: 38,8 s e 57,9 s); a grade foi interrompida na `iris_15x2` r=0,03 e não foi concluída. As execuções com r=0,05 não foram repetidas.

## Baseline do delta 06 (somente `iris_4x2`)

Comandos:

```bash
export PATH=$PWD/.tools/bin:$PATH
.venv/bin/python scripts/run_delta06.py --redes iris_4x2 --parallel 6
.venv/bin/python scripts/frontier_boxes.py rodar --redes iris_4x2 --parallel 8
CEG4N_DOCS=docs/baseline-macos .venv/bin/python scripts/summarize_delta06.py
CEG4N_DOCS=docs/baseline-macos .venv/bin/python scripts/frontier_boxes.py resumir
```

`CEG4N_DOCS` faz os resumos escreverem em `docs/baseline-macos/` e lerem só `runs/`; sem a variável, o comportamento é o de antes. Resultados em `docs/baseline-macos/delta06-*.csv`.

**CEG4N completo, r=0,05, semente 7777.** Os 6 modos/versões deram o mesmo resultado do Linux: QF em 6 iterações, 10 chamadas, 5 testemunhas, todas genuínas.

| Versão | macOS | Linux |
|---|---|---|
| 8.6 (w1, w8, w8b) | 148 s | 898 a 942 s |
| 6.10 (w1, w8, w8b) | 262 a 263 s | 1318 a 1380 s |

**Ciclos nas caixas de fronteira (bits fixos, 2.05, r=0,05).** Os 8 ciclos deram o mesmo resultado, o mesmo número de chamadas e a mesma divisão espúrias/genuínas do Linux, inclusive o inconclusivo de 6.10 w8 em [12,10,10] (8 espúrias).

| Caixa, versão, modo | Chamadas (esp./gen.) | macOS | Linux |
|---|---|---|---|
| [11,14,14] 8.6 w8 | 7 (6/1) | 622 s | 2314 s |
| [11,14,14] 8.6 w8b | 1 (1/0, busca achou) | 115 s | 402 s |
| [11,14,14] 6.10 w8 | 4 (3/1) | 484 s | 1468 s |
| [11,14,14] 6.10 w8b | 1 (1/0, busca achou) | 97 s | 265 s |
| [12,10,10] 8.6 w8 | 4 (3/1) | 400 s | 1490 s |
| [12,10,10] 8.6 w8b | 1 (1/0, busca achou) | 56 s | 188 s |
| [12,10,10] 6.10 w8 | 8 (8/0), inconclusivo | 952 s | 2846 s |
| [12,10,10] 6.10 w8b | 1 (1/0, busca achou) | 128 s | 347 s |

Os tempos não são comparáveis um a um: o Linux rodou 8 a 14 chamadas simultâneas (contenção de CPU, ~2× mais lento) e aqui rodaram 6 a 8; o 6.10 aqui é emulado pelo Rosetta.

## Não coberto

`iris_10x2` e `iris_15x2` (execuções completas e caixas), os 36 programas lado a lado, `compare_esbmc_versions.py`, o ESBMC 7.0, 8.3 e 8.4, e a Tabela I com ESBMC e r=0,05.

## Apresentações (LaTeX)

O binário do Tectonic em `.tools/bin` é o de Linux. No macOS, use o do release 0.17.0 para arm64 (`tectonic-0.17.0-aarch64-apple-darwin.tar.gz`) em `.tools/bin/tectonic-mac`; a primeira compilação baixa os pacotes TeX para `.cache/`:

```bash
TECTONIC_BIN=$PWD/.tools/bin/tectonic-mac bash scripts/build_latex.sh seminario-delta-07.tex
```

O script grava só o PDF e o log da apresentação em `output/pdf/`.
