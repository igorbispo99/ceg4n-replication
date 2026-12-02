# Reprodução do primeiro delta

(Repositório privado original; esta é a versão pública.)
Data das observações: 18/10/2026 (America/Manaus).

## Ambiente

Fedora Linux 44, x86_64; Python global 3.14.8 preservado. O gerenciador uv 0.13.1 foi instalado em `.tools` usando o Python 3.12.14 já fornecido pelo aplicativo. O uv baixou CPython 3.9.25 para `.runtime/python` e criou `.venv`. CPU apenas; uma thread por biblioteca BLAS/OpenMP. Não foi instalado pacote no Python global.

Instalação inicial: `uv pip install --python .venv/bin/python --index-strategy unsafe-best-match -r requirements-smoke.txt`, com cache em `.cache/uv`. A lista primária segue os pins dos autores, com builds CPU de torch e torchvision. Dependências transitivas resolvidas hoje estão integralmente fixadas em `evidence/requirements-freeze.txt`. Isso não é o ambiente histórico idêntico dos autores. A checagem de dependências está em `logs/dependency-check.log`.

Para reinstalar, disponibilizar uv 0.13.1 e rodar:

```bash
bash scripts/bootstrap.sh
# Se usar o uv auxiliar já instalado:
UV_BIN="$PWD/.tools/bin/uv" bash scripts/bootstrap.sh
```

O bootstrap baixa o ZIP fixado, verifica MD5/SHA256 e evita sobrescrever o código se já extraído. Ambientes e arquivos em vendor não são versionados. A origem e todos os hashes constam em `evidence/`.

## Ajustes de compatibilidade

PyTorch 1.11.0+cpu e ONNX Runtime 1.12.1 falharam inicialmente ao carregar porque seus ELF declaravam GNU_STACK com permissão de execução. `scripts/fix_elf_stack.py` remove somente PF_X do segmento GNU_STACK das bibliotecas em `.venv`, passando RWE a RW. Os hashes anteriores e posteriores estão em `evidence/torch-elf-adjustment.json` e `evidence/elf-adjustments.json`. Nenhuma política do sistema foi desabilitada. Reinstalar os wheels desfaz o ajuste. A ferramenta auxiliar patchelf foi consultada, mas essa versão não oferece a opção necessária; a alteração foi feita pelo script versionado.

O pacote não inclui scripts/ nem docker-compose, embora o README os use. O repositório `matosjr/ceg4n-experiments` indicado no README não estava acessível nas consultas HTTPS e SSH. O ZIP, portanto, é a autoridade do código, sem commit Git conhecido: [preencher]. ESBMC instalado: 8.5.0; conversor onnx2c não encontrado no PATH. A compilação de onnx2c requer bibliotecas e compilador Protobuf ausentes e permanece como próximo passo.

## Teste

`iris_3x2` é o menor modelo Iris no pacote (853 bytes ONNX). Existem exemplos Seeds menores, mas Iris é o escopo da proposta. As tentativas completas usam as três propriedades fornecidas de raio 0.01 (IDs 1.01, 2.01 e 3.01). O smoke test mínimo que concluiu usa somente a propriedade 1.01, selecionada explicitamente depois da falha do conjunto completo no GLPK. Ambas as configurações usam top-1, estratégia DONT, NSGAII e semente 7777. Limite externo de 180 segundos. As regiões exatas estão no JSON do artefato e são preservadas entre as evidências selecionadas.

A CLI original fixa `objective='gpfq'`, acionando o quantizador de comparação. As tentativas dessa CLI são identificadas separadamente. O harness `launch_ceg4n_api.py` seleciona `objective='single'`, caminho de quantização estática nativo já presente no código. A busca usa 20 avaliações e uma população de tamanho 1, conforme a implementação nesse modo; isso não deve ser descrito como as 1000 gerações da avaliação do artigo. A mesma precisão é repetida nas três camadas quantizáveis nesse smoke test; a busca independente por camada ficará para o experimento principal.

```bash
.venv/bin/python scripts/run_smoke.py --verifier ESBMC --label nova-esbmc --timeout 180
.venv/bin/python scripts/run_smoke.py --verifier NNEQUIV --property-id 1.01 --label nova-nnequiv-minima --timeout 180
# Tentativa com as três propriedades, que falhou no GLPK:
.venv/bin/python scripts/run_smoke.py --verifier NNEQUIV --label nova-nnequiv-completa --timeout 180
# Para testar especificamente a CLI original:
.venv/bin/python scripts/run_smoke.py --entry cli --verifier ESBMC --label nova-cli --timeout 180
```

Cada label deve ser nova. Não executar duas CLIs simultaneamente: a CLI original escreve em caminhos globais /tmp. A API pode executar em paralelo com isolamento de saídas, mas prefira execuções sequenciais para medir tempos. O harness API encaminha as saídas para runs/LABEL antes de carregar os consumidores das constantes. O wrapper não troca otimizador, quantizador ou verificador; apenas registra execução, define semente, limita threads e isola saídas. Os fontes do ZIP permanecem intactos.

`runs/LABEL/terminal.log` e `result.json` registram comando, diretório, parâmetros, duração, saída e código. `exit_code=124` significa interrupção externa por tempo; `process_return_code` preserva o retorno real do processo morto. Outros códigos não zero significam falha; zero indica término do processo, que precisa ser confrontado com `failure` e as evidências do verificador. As execuções selecionadas estão em evidence/smoke-*.

## Capturas

Não houve acesso à tela do terminal: a sessão oferece somente o navegador. Não há captura de terminal neste delta. Para registrar uma captura real, abrir o terminal na pasta do projeto, executar `bash seminar/tools/capture-terminal.sh` e capturar a janela pelo recurso do sistema. Arquivo da captura manual: [preencher]. A captura `evidence/github-private.jpg` é real, mas comprova apenas a visibilidade privada do repositório.

## Limites

O smoke test não reproduz tabelas, tempos, acurácia ou garantias gerais do artigo. Resultados do NNEquiv, quando disponíveis, não constituem execução do ESBMC. Para o próximo delta: obter e fixar onnx2c, validar geração de C com ESBMC 8.5.0 e então executar/refinar Iris por camada, validando contraexemplos e definindo orçamento experimental.

## Resultados observados

- CLI original, após os ajustes ELF: interrupção externa após 180,912 s, código 124 (processo morto com retorno -9). Não há evidência de que tenha chegado à verificação; a causa da parada não foi isolada. Houve sobreposição parcial com tentativas da API, portanto esse tempo é apenas o orçamento observado, sem uso como benchmark.
- API estática, ESBMC, três propriedades: falha em 9,099 s, código 1. Encontrou [5,5,5], exportou modelos e falhou ao chamar onnx2c antes de iniciar ESBMC. Sem resultado formal do ESBMC.
- API estática, NNEquiv, três propriedades: falha em 7,443 s, código 1, após encontrar [5,5,5] e alcançar a propriedade 3.01. GLPK retornou erro 5 em um problema sem linhas. A mensagem interna menciona timeout/failure, mas o wrapper observou exceção, não esgotamento do limite de 180 s.
- API estática, NNEquiv, apenas propriedade 1.01: execução concluída em 4,632 s, código 0. Uma iteração (índice 0), [2,2,2], failure=0 no histórico e nas estatísticas, zero contraexemplos. Isso cobre busca, quantização, exportação ONNX, verificação e encerramento do framework. Não exercita uma rodada de refinamento disparada por contraexemplo e não estabelece equivalência para as demais regiões ou para todo Iris. A seleção de apenas uma propriedade também altera as restrições iniciais da busca e explica por que os bits não são comparáveis diretamente aos da tentativa completa.

Falhas anteriores ao fluxo também foram preservadas: libtorch_cpu (0,517 s, saída 1) e ONNX Runtime (1,721 s, saída 1), ambas por GNU_STACK.

## Via ESBMC (delta 02)

1. `bash scripts/build_onnx2c.sh` compila Protobuf 21.12 e `onnx2c` (commit 271d0e5) em `.tools/`, sem sudo.
2. `scripts/run_smoke.py` coloca `.tools/bin` no PATH. Para `--verifier ESBMC`, `scripts/launch_ceg4n_api.py` substitui em memória o gabarito de comando do ESBMC: remove `--fixedbv` (aborta com `--interval-analysis` no ESBMC 8.5.0) e acrescenta `2>&1` (o ESBMC 8.5.0 escreve o relatório em stderr, que o CEG4N trata como erro). `vendor/` não é modificado.
3. `.venv/bin/python scripts/run_smoke.py --live --verifier ESBMC [--property-id 1.01] --label NOVA --timeout 900`
4. Capturas reais: `VISUAL_LABEL=NOVA VISUAL_TIMEOUT=900 konsole --separate --hold --profile ceg4n-print -e bash seminar/tools/visual_smoke.sh esbmc` e `spectacle -b -n -a -o arquivo.png`. O perfil `ceg4n-print` é um perfil local do Konsole (fonte Monospace 16).
5. Relatório: `bash scripts/build_latex.sh` (Tectonic) gera `output/pdf/delta-02-ceg4n.pdf` a partir de `output/latex/delta-02-ceg4n.tex`.
