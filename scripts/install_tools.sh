#!/usr/bin/env bash
# Download the exact ESBMC binary used in stages 02-03 into .tools/bin (no sudo).
# The archive and the binary are checked against the hashes of the files used on the original machine.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
dl="$root/.cache/downloads"; bin="$root/.tools/bin"
mkdir -p "$dl" "$bin"

fetch() {  # url file sha256
  [ -f "$dl/$2" ] || curl -fL --retry 3 -o "$dl/$2" "$1"
  echo "$3  $dl/$2" | sha256sum -c -
}

# ESBMC 8.5.0 (release v8.5, Linux x86-64; bundles Boolector 3.2.4, Z3, Bitwuzla, CVC5)
fetch https://github.com/esbmc/esbmc/releases/download/v8.5/esbmc-linux.zip esbmc-linux.zip \
  d8da304dd0dfce6c9f488379f03a72e768bce8598c22478c980e1704247352f1
unzip -o -q -j "$dl/esbmc-linux.zip" release/bin/esbmc -d "$bin"
chmod +x "$bin/esbmc"
echo "d314db72d213859d6cd1cf9045c227489a817cb133dc14d390a5e2663c31ca0a  $bin/esbmc" | sha256sum -c -

"$bin/esbmc" --version
