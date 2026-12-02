#!/usr/bin/env bash
# Real terminal screens for the delta 03 report (run inside Konsole, then capture with Spectacle).
# No transcript replay: every screen runs the actual command.
set -uo pipefail
cd "$(dirname "$0")/../.."
printf 'CEG4N | delta 03 | %s\n\n' "$(date --iso-8601=seconds)"
PS4='$ '
case "${1:-}" in
  run)  # live refinement run, same configuration as runs/t1-esbmc-iris_10x2-r001
    set -x
    .venv/bin/python scripts/run_smoke.py --live --verifier ESBMC --benchmark iris_10x2 --size 0.01 \
      --objective weighted --esbmc-encoding fixedbv --esbmc-solver boolector \
      --label "${VISUAL_LABEL:-visual-t1-esbmc-iris_10x2-r001}" --timeout 3600
    rc=$?; { set +x; } 2>/dev/null;;
  tests)
    set -x
    .venv/bin/python -m pytest --no-header -p no:warnings -v tests | sed -e 's/^tests\///' -e 's/::test_/ /'
    rc=$?; { set +x; } 2>/dev/null;;
  summary)
    set -x
    .venv/bin/python scripts/summarize_table1.py
    rc=$?; { set +x; } 2>/dev/null;;
  sweep)
    set -x
    column -t -s $'\t' logs/esbmc-solver-sweep-iris_4x2-1_01.tsv
    rc=$?; { set +x; } 2>/dev/null;;
  *) echo 'Uso: visual_delta03.sh run|tests|summary|sweep'; exit 2;;
esac
printf '\nCodigo de saida observado pelo shell: %s\n' "$rc"
sleep "${VISUAL_HOLD:-3600}"
