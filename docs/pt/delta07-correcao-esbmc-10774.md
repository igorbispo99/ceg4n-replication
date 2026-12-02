# Delta 07: o `irep2_cast_error` (esbmc/esbmc#10774) está corrigido no ESBMC 8.7, e o ciclo de várias testemunhas muda o desfecho em `iris_10x2`

Data: 21/11/2026. Máquina: macOS arm64 (Apple M3 Max, 16 núcleos), ver [macos.md](macos.md). Contexto do relato: `docs/retomada.md` (delta 06). As propriedades verificadas e os modos `w1`, `w8` e `w8b` estão em [delta06-propriedades.md](delta06-propriedades.md). Este documento responde ao primeiro item dos próximos passos do delta 06 (repetir o comando original do artefato, com `--interval-analysis`, na versão corrigida) e executa os modos `w8` e `w8b` com ele.

## 1. Resumo

- A issue [esbmc/esbmc#10774](https://github.com/esbmc/esbmc/issues/10774), aberta por este projeto em 15/11, foi **fechada como concluída em 16/11**, sem comentários. O conserto está no **ESBMC 8.7** (release de 20/11). Confirmado localmente: o programa mínimo da issue e os programas do CEG4N, que abortavam com `irep2_cast_error` (código 70) no 8.5.0 e no 8.6.0, terminam normalmente no 8.7.
- Com o 8.7, o comando original do artefato (`--interval-analysis --fixedbv`) roda no CEG4N. Nas **três redes**, a execução com `--interval-analysis` dá **o mesmo resultado, os mesmos contraexemplos e o mesmo tempo de ESBMC** que a sem ele (diferença de ≤ 1 s em 3011 a 6649 s). Não há ganho nem perda medidos.
- **`iris_10x2` mudou de desfecho em relação ao Linux** (delta 06: TO na 2.05 com [8,7,9]). Aqui, em uma máquina mais rápida, as chamadas passam pelo limite de 20 min e a busca chega a [12,12,12]. Com uma testemunha (`w1`), o CEG4N declara **S\*** (sucesso falso: os bits são refutados na 2.05). Com `w8` e `w8b`, o ciclo **não aceita o ponto espúrio**: acha um contraexemplo genuíno e a execução termina em **QF**. É a primeira execução completa em que o ciclo de várias testemunhas muda o desfecho.
- `iris_4x2` e `iris_15x2` (QF nas três) seguem a mesma trajetória em todos os modos, e coincidem com o Linux (6 e 14 iterações).
- `--all-witnesses --boolector` aborta no 8.7 (e nas versões 8.3 a 8.6): reportado como [esbmc/esbmc#10913](https://github.com/esbmc/esbmc/issues/10913), com contorno (`--smt-during-symex`) que, no harness real, estourou 25 min.

## 2. O que foi corrigido (segundo o GitHub)

| Item | Detalhe |
|---|---|
| Issue | #10774, "Crash (irep2_cast_error) with --interval-analysis --fixedbv when `<math.h>` is included: ieee_rem2t::do_simplify assumes floatbv". Fechada em 16/11/2026 15:39 UTC pelo mantenedor |
| PR #10780 (commit `73e63cc`, 16/11) | "[simplifier] Do not fold ieee_rem of fixedbv type", `Fixes #10774`. O simplificador deixa um nó `ieee_rem` de tipo não-floatbv sem simplificar. Testes: `regression/floats-regression/github_10774` (SUCCESSFUL) e `github_10774_fail` (FAILED) |
| PR #10779 (17/11) | "[libm] Give the fixedbv models exact remainder and rounding bodies". Em `--fixedbv`, `remainder`, `nearbyint` e `fma` deixam de ser rebaixados a nós só de ponto flutuante e ganham corpos exatos. Complementa o conserto e cobre também uma falha de `nearbyint` na camada SMT |
| Release | v8.7 (20/11/2026, `bcae8f5`), 69 commits à frente de `73e63cc` |

Causa, como no relato do delta 06: desde o PR #7015, `remainder()` e `fmod()` dos modelos da libm viram `ieee_rem2t`, e `--interval-analysis` simplifica também os modelos não chamados; a simplificação supunha ponto flutuante e lançava `irep2_cast_error` com `--fixedbv`.

## 3. Verificação local do conserto

ESBMC 8.5.0, 8.6.0 e 8.7.0 para macOS arm64 (releases oficiais, religados às bibliotecas locais; ver [macos.md](macos.md)). Todas com `-I<resource dir do clang>/include`.

| Teste | 8.5.0 | 8.6.0 | 8.7.0 |
|---|---|---|---|
| A. `#include <math.h>` + `main` vazio, `--interval-analysis --fixedbv` | `irep2_cast_error` (70) | `irep2_cast_error` (70) | termina (`VERIFICATION FAILED`\*) |
| B. A com `--boolector` | `irep2_cast_error` (70) | `irep2_cast_error` (70) | termina (`VERIFICATION FAILED`\*) |
| C. só `--fixedbv --boolector` (sem `--interval-analysis`) | `FAILED`\* | `FAILED`\* | `FAILED`\* |
| D. A com `--no-div-by-zero-check --no-pointer-check --no-bounds-check` | `irep2_cast_error` | `irep2_cast_error` | `VERIFICATION SUCCESSFUL` |
| E. harness `iris_4x2` r=0,01, prop. 1.01, comando do artefato com `--boolector` | `irep2_cast_error` | `irep2_cast_error` | `VERIFICATION SUCCESSFUL` |

\* O `FAILED` do programa mínimo sem as flags do projeto é "division by zero" em `/esbmc-vfs/libc/library/libm/musl/__rem_pio2f.c`, linha 36, e aparece nas três versões sem `--no-div-by-zero-check`. Não tem relação com o `irep2_cast_error`; todas as chamadas do CEG4N já usam essa flag. Não foi testado se acontece no Linux.

## 4. Execuções completas do CEG4N com o 8.7

Todas com r=0,05, objetivo `weighted`, semente 7777, `--boolector`, as 3 propriedades por iteração (1.05, 2.05, 3.05). 12 execuções: 3 redes × {`w1` sem `--interval-analysis`, `w1`, `w8` e `w8b` com `--interval-analysis`}. Resumo em `docs/delta07-execucoes.csv` (uma linha por execução) e `docs/delta07-testemunhas.csv` (uma por testemunha ou busca). "Tempo ESBMC" é a soma das chamadas; "Total" é a duração da execução.

| Rede | Modo | `--interval-analysis` | Resultado | Bits finais | Iter. | Chamadas | Testemunhas (gen./esp.) | Buscas c/ ponto | Tempo ESBMC | Total |
|---|---|---|---|---|---|---|---|---|---|---|
| `iris_4x2` | `w1` | não | QF | – | 6 | 10 | 5 (5/0) | – | 117 s | 135 s |
| `iris_4x2` | `w1` | sim | QF | – | 6 | 10 | 5 (5/0) | – | 117 s | 136 s |
| `iris_4x2` | `w8` | sim | QF | – | 6 | 10 | 5 (5/0) | 0/0 | 136 s | 160 s |
| `iris_4x2` | `w8b` | sim | QF | – | 6 | 10 | 5 (5/0) | 0/0 | 135 s | 160 s |
| `iris_10x2` | `w1` | não | **S\*** | [12,12,12] | 7 | 15 | 7 (6/1) | – | 3012 s | 3040 s |
| `iris_10x2` | `w1` | sim | **S\*** | [12,12,12] | 7 | 15 | 7 (6/1) | – | 3011 s | 3039 s |
| `iris_10x2` | `w8` | sim | **QF** | – | 8 | 16 | 9 (7/2) | 0/0 | 3564 s | 3598 s |
| `iris_10x2` | `w8b` | sim | **QF** | – | 8 | 14 | 7 (6/1) | 1/1 | 3029 s | 3063 s |
| `iris_15x2` | `w1` | não | QF | – | 14 | 26 | 13 (13/0) | – | 6649 s | 6707 s |
| `iris_15x2` | `w1` | sim | QF | – | 14 | 26 | 13 (13/0) | – | 6649 s | 6707 s |
| `iris_15x2` | `w8` | sim | QF | – | 14 | 26 | 13 (13/0) | 0/0 | 6004 s | 6057 s |
| `iris_15x2` | `w8b` | sim | QF | – | 14 | 26 | 13 (13/0) | 0/0 | 6001 s | 6055 s |

S\* = sucesso declarado depois de descartar, na última iteração, um contraexemplo julgado espúrio. QF = nenhum bit atende às propriedades.

### 4.1 `--interval-analysis` não muda nada

Nas três redes, `w1` com e sem `--interval-analysis` têm o mesmo resultado, os mesmos bits, a mesma sequência de testemunhas e o mesmo tempo de ESBMC (117/117 s, 3012/3011 s, 6649/6649 s). Em `iris_4x2` os 5 contraexemplos são idênticos aos do 8.6 sem a opção (baseline em macOS, `docs/baseline-macos/`). Esta análise não distingue "o passo não age nesses programas" de "o efeito é nulo com `--fixedbv`".

### 4.2 `iris_10x2`: o ciclo muda o desfecho

Sequência de bits propostos pelo NSGA-II (igual nos quatro modos, até a iteração 6): [3,2,4], [4,2,4], [4,3,2], [8,7,8], [8,7,9], [8,9,10], [12,12,12]. Duração da primeira chamada da 2.05 em cada iteração (`w1`, com `--interval-analysis`): 48, 75, 80, 80, **499**, 174 e **975 s**. O limite por chamada é de 1200 s.

- **Linux (delta 06, 8.6):** TO na primeira chamada da 2.05 com [8,7,9] (5 iterações). Aqui essa chamada levou 499 s (626 s no `w8`), então não houve TO e a busca continuou. A diferença vem da velocidade da máquina contra um limite fixo de 20 min, e não do ESBMC; o 8.7 não foi executado no Linux.
- **[12,12,12], iteração 6:** a primeira chamada da 2.05 levou 913 a 975 s (perto do limite) e devolveu uma testemunha **espúria**.
  - **`w1`:** a testemunha é descartada, a propriedade fica `inconclusiva` e o CEG4N passa à 3.05, que é provada. Resultado **S\***. Os bits [12,12,12] são refutados na 2.05 pela verificação independente (`scripts/falsify.py`), então o sucesso é falso. É o mecanismo (b) descrito em `retomada.md`.
  - **`w8`:** exclui a bola de raio 2⁻¹⁰ em torno da espúria e chama de novo: a 2.ª testemunha (332 s) também é espúria; a 3.ª (203 s) é genuína. A propriedade termina com `contraexemplo`, o NSGA-II não encontra bits que atendam a todos os pontos e a execução termina em **QF**, sem declarar sucesso.
  - **`w8b`:** a busca em float32 dentro da bola acha um ponto genuíno em 0,0 s, sem nova chamada ao ESBMC. Termina em **QF** com 14 chamadas (contra 16 do `w8`) e ~15% menos tempo (3063 contra 3598 s). Os tempos vêm de execuções simultâneas com outras e podem variar.
- Nos quatro modos, a testemunha da primeira chamada em [12,12,12] é a mesma espúria, e as demais iterações coincidem.

### 4.3 `iris_4x2` e `iris_15x2`

- `iris_4x2`: QF em 6 iterações, 10 chamadas e 5 testemunhas genuínas nos quatro modos, como no delta 06 (8.6 e 6.10) e no baseline em macOS. As execuções `w8` e `w8b` não tiveram testemunha espúria, então o ciclo não agiu.
- `iris_15x2`: QF em 14 iterações, 26 chamadas e 13 testemunhas genuínas nos quatro modos. Mesmo resultado do 8.6 no Linux (delta 06: QF, 14 iterações, 26 chamadas). O tempo total do `w1` foi de ~6700 s contra ~15200 s no Linux (2,3× menos).

## 5. `--all-witnesses` e a issue #10913

O ESBMC tem `--all-witnesses` (enumera várias entradas que violam uma propriedade; a partir da 8.3), que faria no próprio verificador o que o `witness_loop` faz com várias chamadas. Foi testado no 8.7:

| Teste | Resultado |
|---|---|
| `esbmc a1.c --all-witnesses --boolector` (programa mínimo de 6 linhas, `x != 5` com `x` em [0,10]) | aborta: `boolector_push: incremental usage has not been enabled` (saída 134) |
| mesmo programa com `--z3` | 1 testemunha (`x = 5`), `enumeration stopped: UNSAT after 1 witnesses` |
| mesmo programa com `--boolector --smt-during-symex` | igual ao Z3 |
| caixa 2.05 de `iris_4x2` [11,14,14], `--all-witnesses --max-witnesses 8 --boolector` | aborta com a mesma mensagem após 127 s (nas versões 8.3 a 8.6: `boolector_array_assignment: 'e_array' must be an array`) |
| mesma caixa com `--smt-during-symex` | não aborta, mas passou de 1500 s (limite do teste) sem imprimir nenhuma testemunha |

Causa provável (leitura de `master`, b4108c79dd): `boolector_convt` só liga `BTOR_OPT_INCREMENTAL` com `smt-during-symex` ou `smt-assumptions`, mas o laço de enumeração do `--all-witnesses` em `bmc.cpp` chama `solver_ptr->push_ctx()`, que vira `boolector_push`. Reportado como **[esbmc/esbmc#10913](https://github.com/esbmc/esbmc/issues/10913)** (texto em [delta07-issue-all-witnesses-boolector.md](delta07-issue-all-witnesses-boolector.md)), com o programa mínimo e o contorno. O contorno funciona nos programas pequenos mas não é prático no harness real; o ciclo no lado do CEG4N continua necessário. Sem comentário publicado sobre o teste de 1500 s.

A linha do changelog do 8.7 sobre *termination witnesses* (`--termination`, testemunhas YAML de prova de terminação) trata de outra coisa: certificados do formato SV-COMP para laços, não os contraexemplos de uma asserção. Não se aplica a este problema.

## 6. Mudanças nos scripts

- `run_smoke.py` e `launch_ceg4n_api.py`: codificação `--esbmc-encoding fixedbv-ia` (mantém `--interval-analysis --fixedbv`; só roda no 8.7 ou posterior) e versão `--esbmc-version 8.7`.
- `ceg4n_compat.patch_esbmc_template`: aceita `fixedbv-ia` sem remover o `--interval-analysis`. As codificações `floatbv` e `fixedbv` não mudam.
- `compare_esbmc_versions.ESBMC`: entrada `8.7` (`.tools/esbmc-8.7/bin/esbmc`).
- `summarize_delta07.py` (novo): `docs/delta07-execucoes.csv` e `docs/delta07-testemunhas.csv`, com a coluna `interval_analysis`.

Comandos (cada execução; `<rede>` em `iris_4x2`, `iris_10x2` e `iris_15x2`):

```bash
export PATH=$PWD/.tools/bin:$PATH
run() {  # codificação, rótulo, opções extras
  .venv/bin/python scripts/run_smoke.py --verifier ESBMC --benchmark <rede> --size 0.05 --objective weighted \
    --esbmc-encoding "$1" --esbmc-solver boolector --esbmc-version 8.7 --label "$2" --timeout 36000 "${@:3}"
}
run fixedbv    d07-esbmc-<rede>-r005-v87-w1      --witnesses 1
run fixedbv-ia d07-esbmc-<rede>-r005-v87-ia-w1   --witnesses 1
run fixedbv-ia d07-esbmc-<rede>-r005-v87-ia-w8   --witnesses 8
run fixedbv-ia d07-esbmc-<rede>-r005-v87-ia-w8b  --witnesses 8 --search-near
.venv/bin/python scripts/summarize_delta07.py
```

## 7. Limites

- **Contenção de CPU:** as execuções rodaram 2 a 8 de cada vez numa máquina de 16 núcleos, o que desloca os tempos entre modos (por exemplo, `iris_15x2` `w8` e `w8b` ficaram ~10% abaixo do `w1`, o que não deve ser lido como ganho do ciclo). A comparação confiável é dentro da mesma rede e do mesmo modo com e sem `--interval-analysis`.
- **Sem controle sem `--interval-analysis` em `w8` e `w8b`:** só `w1` tem o par com e sem. Os modos `w8` e `w8b` foram comparados com o delta 06 (Linux, 8.6) e com o baseline em macOS, que só cobre `iris_4x2`.
- **O desfecho de `iris_10x2` depende do limite de tempo:** a chamada da 2.05 em [12,12,12] levou 913 a 975 s contra um limite de 1200 s. Em outra máquina ou com mais carga o resultado pode ser TO. Não foi testado se o 8.7 mudaria o desfecho do Linux.
- **Uma semente (7777) e uma execução por configuração:** não há repetições.
- **ESBMC 8.7 só em macOS arm64**, com o Z3 5.4 do wheel `z3_solver-5.4.1.0` (PyPI) e as demais bibliotecas do conda-forge. Não há execução no Linux.
- **Não executados:** as caixas de fronteira e os 36 programas lado a lado com o 8.7; `iris_10x2` e `iris_15x2` com o 6.10; controles sem `--interval-analysis` em `w8` e `w8b`.
- O conserto foi verificado por execução e pelo conteúdo dos PRs, não pelo conjunto de regressão do ESBMC.
- A causa dos contraexemplos espúrios (diferença entre `--fixedbv` e float32) não depende deste bug e continua aberta.

## 8. Próximos passos sugeridos

1. Repetir `iris_10x2` com `w1`, `w8` e `w8b` em condições controladas (uma execução por vez, sem disputa de CPU) e com a primeira chamada da 2.05 em [12,12,12] a 20 min, para saber se o desfecho S\* → QF se mantém quando a chamada passa do limite. Incluir o controle sem `--interval-analysis` em `w8` e `w8b`.
2. Variar a semente e K (número de chamadas) e o raio da exclusão em `iris_10x2`, a única rede em que o ciclo agiu.
3. Medir as caixas de fronteira e os 36 programas lado a lado no 8.7, com e sem `--interval-analysis`, para quantificar o ganho do passo onde ele poderia agir.
4. Acompanhar a #10913 e, quando houver correção, avaliar `--all-witnesses --max-witnesses K` com Boolector no lugar de várias chamadas.
5. Opcional: comentar na #10913 o resultado do contorno no harness real (1500 s sem testemunha).
