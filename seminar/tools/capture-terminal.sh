#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
printf '%s\n' 'CEG4N - evidências reais das execuções locais'
for run in evidence/smoke-*/result.json; do
  printf '\n%s\n' "$run"
  cat "$run"
done
printf '\n%s\n' 'Para ler os logs completos: less evidence/smoke-*/terminal.log'
printf '%s\n' 'Para uma nova execução: .venv/bin/python scripts/run_smoke.py --label captura-manual --verifier NNEQUIV --property-id 1.01 --timeout 180'
