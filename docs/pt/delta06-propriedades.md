# Delta 06: as propriedades verificadas em cada caso

Este documento descreve o que o ESBMC é chamado a provar em cada experimento do delta 06 (execuções completas do CEG4N, ciclos nas caixas de fronteira e comparação lado a lado de versões). Fontes: `vendor/ceg4n-experiments/data/properties/iris_*.json`, o harness em C de `evidence/delta05/harness/<caso>/main_<id>.c`, `scripts/ceg4n_compat.py` (`witness_loop`, `exclusion_harness`) e `scripts/frontier_boxes.py`. Os modos (`w1`, `w8`, `w8b`) estão em `scripts/run_delta06.py`.

## 1. A propriedade-base: equivalência top-1 numa caixa

Cada rede Iris (`iris_4x2`, `iris_10x2`, `iris_15x2`) tem 9 propriedades nos arquivos do artefato: 3 pontos de entrada × 3 raios (0,01, 0,03 e 0,05). O identificador é `<ponto>.<raio×100>`:

| Id | Ponto | Raio (L∞) |
|---|---|---|
| 1.01, 1.03, 1.05 | ponto 1 (classe 0 da rede original) | 0,01, 0,03, 0,05 |
| 2.01, 2.03, 2.05 | ponto 2 (classe 1) | 0,01, 0,03, 0,05 |
| 3.01, 3.03, 3.05 | ponto 3 (classe 2) | 0,01, 0,03, 0,05 |

Para `iris_4x2`, os centros são `x1=(0,139; 0,417; 0,068; 0,083)`, `x2=(0,694; 0,333; 0,644; 0,542)` e `x3=(0,611; 0,417; 0,814; 0,875)`. Cada propriedade traz a caixa `[x−r, x+r]` nas 4 entradas e a saída original `y` do centro. As caixas das redes maiores usam os mesmos 3 pontos e raios.

O programa em C que o ESBMC verifica (`main_<id>.c`) é, para cada propriedade:

```c
x[0][w] = nondet_float();                          // 4 entradas simbólicas
__ESBMC_assume(lower_bounds[0][w] <= x[0][w] && x[0][w] <= upper_bounds[0][w]);
original(x, original_output);                       // rede original (original.h, float)
quantized(x, quantized_output);                     // rede quantizada com os bits do caso (quantized.h)
__ESBMC_assert(top1(original_output) == top1(quantized_output), "Networks not equivalent.");
```

Em palavras: para toda entrada `x` da caixa, a classe prevista pela rede original (argmax das 3 saídas) deve ser igual à da rede quantizada. A classe do centro não entra na verificação: a propriedade compara as duas redes entre si em toda a caixa, não com o rótulo.

- **SUCCESSFUL:** a caixa inteira é equivalente.
- **FAILED:** o ESBMC devolve uma testemunha `x` em que as classes diferem.
- Nesta bateria, a opção `EQUIVALENCE` fica em 0 (top-1). A variante ε (diferença máxima entre saídas) não é usada.
- Toda chamada usa `--fixedbv --boolector` sem `--interval-analysis` (esbmc/esbmc#10774). Com `--fixedbv` o ESBMC calcula as redes em ponto fixo (16 bits fracionários).

### Variante com pares (delta 05, usada como referência)

`pares_<id>.c` troca a asserção única por 6 asserções, uma por par de classes `(original → quantizada)`: `0→1`, `0→2`, `1→0`, `1→2`, `2→0`, `2→1`. Serve a `--multi-property --pairwise`, não ao ciclo do delta 06.

## 2. Testemunha genuína ou espúria

Uma testemunha do ESBMC só vale como contraexemplo depois do replay do CEG4N (`Iteration._is_valid`): o ponto é avaliado em float32 nas redes original e quantizada, e é **genuína** se as classes diferem, **espúria** se coincidem. Como o ESBMC calcula em ponto fixo, os pontos espúrios surgem perto de uma fronteira de decisão, onde a diferença de aritmética decide a classe.

No artefato original, uma testemunha espúria faz o CEG4N descartá-la e passar à próxima propriedade, e a propriedade conta como verificada (resultado S*). O delta 06 muda isso na própria propriedade.

## 3. Ciclo de várias testemunhas (`witness_loop`)

Para uma propriedade `P` com K chamadas (K = 8 em `w8` e `w8b`; K = 1 reproduz o artefato):

1. O ESBMC verifica `P`.
2. Se devolve SUCCESSFUL: `P` está **verificada** (na 1.ª chamada) ou **verificada fora das exclusões** (depois de exclusões).
3. Se devolve uma testemunha genuína: `P` termina com **contraexemplo**.
4. Se devolve uma espúria `p`:
   - **w8:** a bola L∞ de raio 2⁻¹⁰ (≈ 9,8e-4) em torno de `p` sai da caixa, com uma asserção adicional por testemunha espúria no programa em C, e o ESBMC é chamado de novo:
     ```c
     __ESBMC_assume(!(x[0][0] >= p0-r && x[0][0] <= p0+r && ... && x[0][3] <= p3+r));
     ```
   - **w8b:** antes de excluir, procura em float32, dentro da bola, um ponto em que as duas redes discordam (amostragem e bissecção de segmentos até pontos de outra classe). Se achar, o ponto é um contraexemplo genuíno sem outra chamada ao ESBMC.
5. Se as K chamadas acabam sem genuína nem prova: **inconclusiva**, e a execução segue como no artefato.
6. Se uma chamada chega a 20 min (TO) ou falha: **limite** ou **falha**, e a iteração do CEG4N termina.

Cada passo vira uma linha `D06 {json}` no `terminal.log`. A exclusão de uma bola não prova nada sobre o resto da caixa, então um SUCCESSFUL depois de exclusões não equivale a uma prova de toda a caixa.

## 4. Propriedades em cada experimento

### 4.1 Execuções completas do CEG4N (`run_delta06.py`, `summarize_delta06.py`)

- **Rede:** `iris_4x2`, `iris_10x2`, `iris_15x2`. **Raio:** 0,05. **Objetivo:** `weighted`, semente 7777.
- **Propriedades por iteração:** `1.05`, `2.05`, `3.05`, verificadas em sequência. Os contraexemplos genuínos das três entram no NSGA-II, que propõe novos bits, e o ciclo repete.
- **Pontos iniciais:** os 3 centros das propriedades (a primeira linha da busca mostra `3 pontos`).
- **Bits:** variam a cada iteração; o harness é regenerado com os pesos quantizados da vez.
- **Modos:** `w1`, `w8`, `w8b` nas versões 6.10 e 8.6: 3 redes × 2 versões × 3 modos = 18 execuções.
- **Em todas, a propriedade que decide é a 2.05:** a caixa dela contém pontos das classes 1 e 2 da rede original (é a única das 27 caixas assim), isto é, atravessa uma fronteira de decisão. Nas 18 execuções, as 117 testemunhas devolvidas pelo ESBMC são todas da 2.05; a 1.05 e a 3.05 não produziram nenhuma (`docs/delta06-testemunhas.csv`).
- **Resultado final:** QF (sem bits que atendam às propriedades), TO (chamada com 20 min), S ou S*.

### 4.2 Ciclos nas caixas de fronteira (`frontier_boxes.py`)

Uma única propriedade, **2.05 com r = 0,05**, com os bits fixos (sem NSGA-II). Programas de `evidence/delta05/harness/`. Os bits são os da reprodução ou os do artigo (campo `origem` de `case.json`) nos quais os deltas 03 e 05 encontraram pontos espúrios.

| Caso | Rede | Bits | Origem dos bits |
|---|---|---|---|
| `iris_4x2-r005-b11_14_14` | `iris_4x2` | [11, 14, 14] | reprodução (S* no delta 03) |
| `iris_4x2-r005-b12_10_10` | `iris_4x2` | [12, 10, 10] | artigo (Tabela I) |
| `iris_15x2-r005-b7_6_5` | `iris_15x2` | [7, 6, 5] | reprodução |
| `iris_10x2-r005-b8_7_9` | `iris_10x2` | [8, 7, 9] | artigo |
| `iris_10x2-r005-b12_12_12` | `iris_10x2` | [12, 12, 12] | reprodução |

Cada caso roda em 6.10 e 8.6 e nos modos `w8` e `w8b`: 5 × 2 × 2 = 20 ciclos. Termos por ciclo: até 8 chamadas, 1200 s por chamada, bola de raio 2⁻¹⁰. O replay compara, em float32, a rede original (ONNX Runtime) com a quantizada pelo quantizador do artefato.

### 4.3 Comparação lado a lado (`side_by_side_esbmc.py`)

Os 12 casos da Tabela I (rede, raio e bits da reprodução ou do artigo) × as 3 propriedades do raio do caso = **36 programas** em C. Para r = 0,01 são `1.01`, `2.01` e `3.01`; para r = 0,03, `1.03`, `2.03` e `3.03`; para r = 0,05, `1.05`, `2.05` e `3.05`. Cada programa roda nas configurações 6.10 do artigo (com `--interval-analysis`), 6.10 e 8.6 com `--fixedbv --boolector`; o delta 06 não usa o ciclo aqui, só compara vereditos, contraexemplos, tempo e memória.

## 5. O que o resultado de cada propriedade significa

| Resultado | Significado | Quando aparece |
|---|---|---|
| `verificada` | O ESBMC provou a caixa na 1.ª chamada | 1.05 e 3.05 nas execuções completas |
| `verificada_fora_das_exclusoes` | A prova vale só fora das bolas excluídas | depois de testemunhas espúrias |
| `contraexemplo` | Há ponto genuíno (ESBMC ou busca em float32) | 2.05 em `iris_4x2` e `iris_15x2` |
| `inconclusiva` | Esgotou as K chamadas só com espúrias | `iris_4x2` [12,10,10], 6.10, `w8` (8 espúrias) |
| `limite` | A chamada chegou a 20 min | `iris_10x2` nos 8 ciclos de fronteira, 2.05 |
| `falha` | O ESBMC terminou sem veredito legível | não ocorreu nos 20 ciclos de fronteira |

## 6. Limites

- Os pontos espúrios vêm da diferença entre o ponto fixo do ESBMC (`--fixedbv`) e o float32 do replay, não da versão do ESBMC. Um genuíno do próprio ESBMC pode ter margem de 2,6e-6, menor que a de vários espúrios, então nenhum limiar de margem separa genuínos de espúrios.
- Excluir uma bola de raio 2⁻¹⁰ em 4 dimensões cobre uma fração pequena da caixa de lado 0,1; por isso as testemunhas seguintes se afastam pouco das anteriores (20 de 23 também espúrias).
- Não há prova de que toda a caixa seja equivalente nem de que não haja genuínos fora das bolas excluídas, quando o ciclo termina em `verificada_fora_das_exclusoes` ou `inconclusiva`.
- A quantização do artefato é simétrica, por camada, com escala compartilhada por pesos e vieses; as propriedades valem para esse mapeamento (`ceg4n/quantization/static.py`).
