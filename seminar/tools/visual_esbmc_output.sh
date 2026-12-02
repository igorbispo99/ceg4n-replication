#!/usr/bin/env bash
# Show real ESBMC output and generated C from a finished run (default: visual-esbmc-3-konsole).
cd "$(dirname "$0")/../.."
d="runs/${1:-visual-esbmc-3-konsole}/abstractions/esbmc/iris_3x2"
cd "$d"
printf '$ cd %s\n\n' "$d"
printf '$ grep -hE "VERIFICATION|properties failed" main_*_01.c-output.txt\n'
grep -hE "VERIFICATION|properties failed" main_*_01.c-output.txt
printf '\n$ sed -n 99,106p main_1_01.c\n'; sed -n 99,106p main_1_01.c
sleep "${VISUAL_HOLD:-300}"
