#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Prerequisite: uv 0.13.1 on PATH (or at .tools/bin/uv).
UV_BIN="${UV_BIN:-uv}"
export UV_CACHE_DIR="$PWD/.cache/uv"
export UV_PYTHON_INSTALL_DIR="$PWD/.runtime/python"
"$UV_BIN" python install --no-bin 3.9.25
"$UV_BIN" venv --python 3.9.25 .venv
python3 scripts/fetch_artifact.py
"$UV_BIN" pip install --python .venv/bin/python --index-strategy unsafe-best-match --extra-index-url https://download.pytorch.org/whl/cpu -r evidence/requirements-freeze.txt
python3 scripts/fix_elf_stack.py
"$UV_BIN" pip install --python .venv/bin/python -r requirements-dev.txt
"$UV_BIN" pip check --python .venv/bin/python
