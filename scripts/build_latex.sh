#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd "$(dirname "$0")/.." && pwd)"
export XDG_CACHE_HOME="$project_dir/.cache"
compiler="${TECTONIC_BIN:-$project_dir/.tools/bin/tectonic}"
cd "$project_dir/seminar/latex"
"$compiler" --keep-logs --outdir ../pdf "${1:-delta-02-ceg4n.tex}"
