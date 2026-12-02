#!/usr/bin/env bash
# Seminário final: iris_10x2, r=0,05, ESBMC 8.7, uma execução por vez (sem disputa de CPU),
# modos w1 e w8b, sementes 7777, 1 e 2. Pedido da avaliação da semana 12.
set -u
cd "$(dirname "$0")/.."
export PATH=$PWD/.tools/bin:$PATH
for seed in 7777 1 2; do
  for mode in w1 w8b; do
    label=dfin-esbmc-iris_10x2-r005-v87-s$seed-$mode
    [ -f runs/$label/result.json ] && continue
    extra=(--witnesses 1); [ $mode = w8b ] && extra=(--witnesses 8 --search-near)
    echo "$(date '+%F %T') início $label"
    .venv/bin/python scripts/run_smoke.py --verifier ESBMC --benchmark iris_10x2 --size 0.05 --objective weighted \
      --esbmc-encoding fixedbv --esbmc-solver boolector --esbmc-version 8.7 --seed $seed --label $label \
      --timeout 36000 "${extra[@]}" > /dev/null 2>&1
    echo "$(date '+%F %T') fim $label: $(grep -o '"status": *"[^"]*"' runs/$label/result.json)"
  done
done
