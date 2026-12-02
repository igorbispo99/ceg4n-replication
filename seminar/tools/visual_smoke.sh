#!/usr/bin/env bash
# Execute an actual CEG4N smoke test in the PTY provided by ttyd.
# No transcript replay and no prewritten terminal output.
set -uo pipefail
cd "$(dirname "$0")/../.."
case "${1:-success}" in
  success) label=visual-nnequiv-1; verifier=NNEQUIV; extra=(--property-id 1.01);;
  full) label=visual-nnequiv-3; verifier=NNEQUIV; extra=();;
  esbmc) label=visual-esbmc-3; verifier=ESBMC; extra=();;
  esbmc1) label=visual-esbmc-1; verifier=ESBMC; extra=(--property-id 1.01);;
  *) echo 'Uso: visual_smoke.sh success|full|esbmc|esbmc1'; exit 2;;
esac
label="${VISUAL_LABEL:-$label}"
printf 'CEG4N | Iris 3x2 | %s\n' "$(date --iso-8601=seconds)"
printf 'Execucao local ao vivo | saida integral em runs/%s/terminal.log\n\n' "$label"
PS4='$ '
set -x
.venv/bin/python scripts/run_smoke.py --live --verifier "$verifier" "${extra[@]}" --label "$label" --timeout "${VISUAL_TIMEOUT:-180}"
observed_exit=$?
set +x
printf '\nCodigo de saida observado pelo shell: %s\n' "$observed_exit"
printf 'Execucao encerrada.\n'
# Keep the real PTY screen available for a screenshot until ttyd is stopped.
sleep "${VISUAL_HOLD:-3600}"
