# `--all-witnesses --boolector` no ESBMC 8.8 (29/11/2026)

ESBMC 8.8.0, `esbmc-macos.zip` do release oficial v8.8 (SHA-256 `362551779aeae59d74a093a64f52521619a341d098c6a91b1671dfa758d04101`), bibliotecas religadas para `.tools/conda` e `.tools/z3-5.4` como na 8.7. Todas as chamadas com `-I$(xcrun clang -print-resource-dir)/include`.

| Teste | 8.7 | 8.8 |
|---|---|---|
| `a1.c` (programa mínimo da #10913), `--all-witnesses --boolector` | aborta: `boolector_push: incremental usage has not been enabled` | 1 testemunha (`x = 5`), como o Z3 |
| `f1.c`, `f2.c`, `h1.c` (float, vetor de float e entrada no formato do harness), `--fixedbv`/`--floatbv`, Boolector e Z3, `--max-witnesses 3` | – | 3 testemunhas em todos |
| caixa 2.05 de `iris_4x2` com bits [11,14,14] (`evidence/table1/t1-esbmc-iris_4x2-r005/abstractions/esbmc/iris_4x2/main_2_05.c`), opções do artefato sem `--interval-analysis`, `--fixedbv --boolector --all-witnesses --max-witnesses 8` | aborta após 127 s (`boolector_push`) | **aborta após 89 s** com `[boolector] boolector_eq: nodes must have equal sorts` (saída 134, 0,59 GB) |

A correção da #10913 (PR #10919) resolve o caso mínimo. No harness real do CEG4N, a primeira resolução termina (89 s) e a falha aparece depois, ao montar a enumeração, com um erro diferente.

## Caso isolado

Redução do harness (`reduced-harness.c`, sem a rede) até `min-2d-symbolic-index.c`: um vetor 2D `int a[1][3]` de entradas `nondet` lido com índice simbólico `a[0][k]`. Falha com todos os solvers na 8.8 (`min-2d-matrix.txt`): Boolector `boolector_eq: nodes must have equal sorts`, Z3 `Sorts (Array (_ BitVec 2) (_ BitVec 32)) and (_ BitVec 32) are incompatible`, Bitwuzla `mk_term`. Na 8.7 o mesmo programa já falhava com `to_array_type() called on type whose type_id is signedbv`. Controles que funcionam na 8.8: vetor 1D com índice simbólico (`control-1d-symbolic-index.c`) e vetor 2D com índice constante (`control-2d-constant-index.c`). Provável origem: `same_value()` em `witnesses.cpp`, introduzida no PR #10927 (inalterada na `master` em 29/11). Reportado em 29/11 como [esbmc/esbmc#11249](https://github.com/esbmc/esbmc/issues/11249) (texto em `docs/issue-all-witnesses-2d-array.md`).
