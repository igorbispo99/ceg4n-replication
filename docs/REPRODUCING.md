# Reproducing the results

This is the historical research workflow preserved by **RefineEquiv**, an extension of CEG4N. For everyday command-line usage, start with [USAGE.md](USAGE.md). The commands below retain their original script names and defaults for traceability.

Three levels, from cheap to expensive. Level 1 needs no verifier run.

| Level | What it shows | Time | Needs |
|---|---|---|---|
| 1. Recompute summaries and tests from committed evidence | The tables in `results/` follow from `evidence/`; counterexamples replay on the networks | seconds to minutes | Environment only |
| 2. Re-run the NNEquiv grid and the short ESBMC runs | Re-execution of Table I rows | minutes | + ESBMC, onnx2c |
| 3. Full re-execution of the ESBMC grid and the extensions | Everything | hours to days | + 8–64 GB RAM, many cores |

## Requirements

- Linux x86-64 (tested on Fedora and Ubuntu 24.04 under WSL2); macOS arm64 was used for some deltas (notes in `docs/pt/macos.md`). Windows without WSL is not supported.
- `git`, `curl`, `unzip`, `cmake`, a C++ compiler, `python3`, [uv](https://docs.astral.sh/uv/) 0.13.1. No `sudo`: everything installs into `.venv`, `.runtime`, `.cache`, `.tools`, `vendor` (all git-ignored).
- Disk: about 2 GB for the environment and tools, 1.5 GB more for the ESBMC version collection.
- Memory: with `--fixedbv --boolector` no verification exceeded 0.6 GiB and complete runs stayed under 0.7 GiB. Other solvers (Bitwuzla, Z3, CVC5) exceeded 26 GB within minutes on these programs; **always run ESBMC under a memory limit** (see below). GPU is not used (`CUDA_VISIBLE_DEVICES=''`).
- Network access to zenodo.org, GitHub releases and the PyTorch CPU wheel index during setup.

## Setup

```bash
bash scripts/bootstrap.sh        # uv env (Python 3.9.25), pinned deps, artifact download + MD5/SHA-256 check
bash scripts/install_tools.sh    # ESBMC 8.5.0, Tectonic; SHA-256 checked
bash scripts/build_onnx2c.sh     # Protobuf 21.12 + onnx2c 271d0e5 (~10 min)
```

Determinism: `PYTHONHASHSEED=7777`, single-threaded BLAS/OpenMP, NSGA-II seed 7777 unless `--seed` is given. ESBMC runs are subject to the 20 min per-property limit, so wall-clock-dependent outcomes (TO) can change on a slower or busier machine; run one ESBMC grid at a time.

## Level 1: committed evidence

```bash
.venv/bin/python -m pytest tests            # fast suite (replays counterexamples, checks evidence consistency)
.venv/bin/python scripts/summarize_table1.py  # regenerates results/tabela1-reproducao.csv from evidence/table1
```

Expected summary line: `Concluídas: 18/18; status igual: 16; bits iguais: 12`. The suite also has 13 slow tests that re-execute CEG4N/ESBMC: `pytest tests --slow` (about 5 minutes).

## Level 2 and 3: re-running experiments

```bash
.venv/bin/python scripts/run_table1.py --verifiers NNEQUIV                # seconds
# ESBMC grid of Table I, ~2.5 h; memory-limited via systemd on Linux
systemd-run --user --scope -p MemoryMax=3G -p MemorySwapMax=0 \
  .venv/bin/python scripts/run_table1.py --verifiers ESBMC --esbmc-encoding fixedbv --esbmc-solver boolector
.venv/bin/python scripts/summarize_table1.py
```

Runs land in `runs/<label>/` (git-ignored); finished labels are skipped, so interrupted grids can be resumed. Extensions: the commands per stage are kept in the Portuguese seminar README (`docs/pt/README-seminario.md`, sections "Delta 04" to "Delta 06"), with every script documented in its docstring. The final serial repetition is `bash scripts/run_final_serial.sh`.

## Checking you reproduced the same thing

- Status/bits of each row: `results/tabela1-reproducao.csv` columns `status_match`, `bits_match`.
- The 9 NNEquiv runs and the ESBMC runs of `iris_4x2` with r = 0.01 and 0.03 reproduced bit for bit on a second machine (Ubuntu 24.04 under WSL). Other ESBMC rows depend on timing and version and may differ.
- Anything you cannot reproduce is valuable: please open an issue with your `result.json` and `terminal.log`.

## Known caveats

- `scripts/*.sh` and the tests assume a POSIX shell; Windows users should use WSL2.
- Paths recorded inside `evidence/` are those of the original machines (see [EVIDENCE.md](EVIDENCE.md)).
- What was validated from a clean environment for this release, and what was not, is recorded in `CHANGELOG.md`.
