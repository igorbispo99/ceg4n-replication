# Methodology

## Problem and the original method (summary, not our contribution)

Post-training quantization of a feed-forward classifier reduces the bit-width of each layer. CEG4N (Matos Jr. et al., 2024) searches per-layer bit-widths and, for each *property* (an input box of radius `r` around a data point, requiring top-1 equivalence between the original and quantized network), asks a verifier for a counterexample. A counterexample is validated on both networks; valid ones are added to the data used by the next search iteration, until every property holds (status **S**), the search runs out of precision (**QF**), the verifier times out (**TO**) or fails (**VF**). Readers should consult the paper for the algorithm and the formal definitions; we do not restate them here.

## Replication design

**Goal.** Check, as a replication, whether the authors' public artifact reproduces Table I for the Iris benchmarks, and examine how robust the outcomes are to the verifier version, the numeric encoding and the search.

**Subjects.** Networks `iris_4x2`, `iris_10x2`, `iris_15x2`; radii r ∈ {0.01, 0.03, 0.05}; verifiers ESBMC and NNEquiv: 18 runs. Properties are the artifact's `data/properties/*.json`.

**Configuration of the replication ("delta 03").** Objective `weighted` (per-layer weighted sum, 1000 generations), NSGA-II with the artifact's population settings, equivalence TOP, seed 7777, 20 min limit per property (the artifact's own), ESBMC 8.5.0 with `--fixedbv --boolector` (no `--interval-analysis`), CPU only, one thread per BLAS/OpenMP library. Exact command lines are stored in every `evidence/**/result.json`.

**Metrics.** Final status (S/QF/TO/VF), number of iterations, final bit-widths, and wall-clock time. A row *matches* the paper when the status is equal (`status_match`) or the bit-widths are equal (`bits_match`). Iteration counts are reported but not used for matching.

**Independent checks (our additions).**

- Counterexamples are replayed on the original and quantized networks in float32 (ONNX Runtime and PyTorch) by the test suite.
- `scripts/falsify.py` searches the final bit-widths of every run, ours and the paper's, for float32 counterexamples by sampling and bisection, without using either verifier.
- The C program given to ESBMC is checked against the networks and against each property's box (`tests/test_esbmc_abstraction.py`).

**Extensions** (each documented in its report under `seminar/` and in the CSVs in `results/`):

| Extension | Question | Entry point |
|---|---|---|
| Greedy search | Does a deterministic search find bits as small as NSGA-II's, faster? | `scripts/greedy_search.py`, `run_table1.py --search greedy` |
| Seeds | How sensitive is NSGA-II (population 1) to the seed? | `run_table1.py --seed N` (seeds 1..10 with NNEquiv) |
| ESBMC versions | Do 6.10, 7.0, 8.5, 8.6 give the same verdicts with equal options? | `compare_esbmc_versions.py`, `bisect_esbmc.py` |
| Spurious witnesses | Why does the verifier return points that are not counterexamples in float32? | `frontier_boxes.py`, `summarize_delta08.py` |
| Multi-witness loop | Does excluding the neighbourhood of a spurious witness, and optionally searching it in float32, recover genuine counterexamples? | `run_smoke.py --witnesses K --search-near` |

## Deviations from the original setup

| # | Deviation | Motivation | Possible implication |
|---|---|---|---|
| 1 | ESBMC 8.5.0 instead of the artifact-era version (not confirmed) | Only version we could run with onnx2c output on current systems | Timings and some counterexample points can differ; verdicts were equal for 6.10 vs 8.6 on the compared programs |
| 2 | `--interval-analysis` dropped | `irep2_cast_error` on 8.5/8.6 (esbmc#10774) | None observed (8.7 comparison), but not shown for every program |
| 3 | `--boolector` pinned | Bitwuzla exceeds 27 GB on these programs | Solver choice can change which counterexample is returned |
| 4 | Pinned modern wheels, CPU PyTorch, Python 3.9.25 | Historical environment unavailable | Numerical differences below the margins we measured are possible |
| 5 | CLI entry replaced by API harness (objective `weighted`) | The CLI hard-codes the comparison quantizer `gpfq` | None for Table I; the paper's objective is used |
| 6 | ELF stack flag fix for two wheels | Loader failure | None |
| 7 | Machine differs (Fedora/WSL x86-64 and macOS arm64 for some deltas) | Availability | Wall-clock times are not comparable to the paper's |

## Quantization mapping and scope of validity

The artifact's quantization is symmetric, per layer, with one scale shared by weights and biases; inputs and activations stay float32 (`ceg4n/quantization/static.py` in the artifact). Every result is valid for that mapping only.
