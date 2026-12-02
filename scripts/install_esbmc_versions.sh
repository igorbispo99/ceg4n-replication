#!/usr/bin/env bash
# Delta 05: the other ESBMC releases compared with 8.5.0, into .tools/esbmc-<version>/bin (no sudo).
# Each download and each extracted executable is checked against the hash of the file used in the report.
# The 6.10 and 7.0 installers are self-extracting shell scripts: only their tar payload is extracted,
# the scripts are never executed. Usage: bash scripts/install_esbmc_versions.sh [version ...]
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
dl="$root/.cache/downloads/esbmc"
mkdir -p "$dl"

# version | asset | sha256 of the asset | path of the executable in the asset | sha256 of the executable
releases='
6.10|ESBMC-Linux.sh|9f6b3e923fcf8c0e0c776a00fa797043451d89ddcc93b3ba31d50b0b9cbba80b|bin/esbmc|3ee49d9f6002b5bb3368069488fc09f96a3391b1227af2ecfc6bbf3df3cfaefb
7.0|ESBMC-Linux.sh|84aba5fbc86fefbd50589e2b6afc6f553882d306ebf3eb7ca58c8511e6f51300|bin/esbmc|b6ab0ddef7e7796b70ace910d31b35e7cc60c97151bb0f97fad65b618363d09b
7.4|esbmc-linux.zip|31063ca2ba95daa3249d49a865b7862d51bb3d6ed2633701099cb68d778fbd5c|linux-release/bin/esbmc|5a8a77d8bf6772135c76d044620d0b135a59d57be15fd72e5bf69c04dde2f1a7
7.11|esbmc-linux.zip|1a3e7c0df4a6239c6085132a2021677da8872d9420d0a2f04f06b663c225542a|bin/esbmc|0d1ca71ad7c328b1980b9238df2dc0723dd881659c6c778be85f22a7a60a5f6f
8.0|esbmc-linux.zip|0573f4fb0b1d189d996258eedf0d777cce2b03f37fc9aec14ab292f414181e08|bin/esbmc|0e3823ceab05116c233a16d11554c2a6febcb26c939ffd91af58ae62224af677
8.3|esbmc-linux.zip|982097d9987c40cd66bfcf1c7cb12a27cab89903571fe815a566e403345f04ab|bin/esbmc|16d29009b7bc90d8e1cca01e7cccfaa3be3aac75c45c075a2813d3b3c5718f4f
8.4|esbmc-linux.zip|68bb71128e0c3c2db090955e7a302533a8a11a9d898df7f169c22311a0ec5078|bin/esbmc|40d57153c490e8456c7a650da2561de7772137b3d0ef224ae3bc408445f42c6e
8.6|esbmc-linux.zip|07b00b4a2590fe285edb5ce063ca2e5fbb368bbe556cfe139014c173717637f6|release/bin/esbmc|4f9e846eaa56be8ba0f6b50c5c2772b1e488e82ab35e4e71e79627b6eed2ce2b
'
wanted=("$@")

echo "$releases" | while IFS='|' read -r v asset sha inner exe_sha; do
  [ -n "$v" ] || continue
  if [ ${#wanted[@]} -gt 0 ] && [[ ! " ${wanted[*]} " == *" $v "* ]]; then continue; fi
  dest="$root/.tools/esbmc-$v/bin"
  if [ -x "$dest/esbmc" ] && echo "$exe_sha  $dest/esbmc" | sha256sum -c --status -; then
    echo "esbmc $v: já instalado"; continue
  fi
  file="$dl/${asset/ESBMC-Linux.sh/ESBMC-$v-Linux.sh}"; file="${file/esbmc-linux.zip/esbmc-$v-linux.zip}"
  [ -f "$file" ] || curl -fL --retry 3 -o "$file" "https://github.com/esbmc/esbmc/releases/download/v$v/$asset"
  echo "$sha  $file" | sha256sum -c -
  mkdir -p "$dest"
  case "$asset" in
    *.sh)  # payload starts after the script's 'exit 0' line
      start=$(( $(grep -an '^exit 0$' "$file" | head -1 | cut -d: -f1) + 4 ))
      tail -n +"$start" "$file" | tar -xz -C "$root/.tools/esbmc-$v" "$inner" ;;
    *.zip) unzip -o -q -j "$file" "$inner" -d "$dest" ;;
  esac
  chmod +x "$dest/esbmc"
  echo "$exe_sha  $dest/esbmc" | sha256sum -c -
done
