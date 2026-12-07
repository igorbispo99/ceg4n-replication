# Using RefineEquiv

RefineEquiv is a source-checkout tool built on the CEG4N implementation of Matos Jr., Bessa, Manino, Song and Cordeiro. It runs the original quantization-and-verification loop with explicit options for this repository's additions. Start with the installation steps in [README](../README.md#get-started).

## Supported problem

For an original classifier and the artifact's input boxes, search for per-layer bit-widths whose quantized network preserves the original's top-1 predictions. The input domain is the union of the selected boxes; it is not the whole input space. Quantization, property construction and the default NSGA-II search come from CEG4N.

The public CLI supports the validated Iris networks `iris_4x2`, `iris_10x2` and `iris_15x2`, with radii 0.01, 0.03 and 0.05. Other benchmarks in the downloaded artifact have not been validated here. A generic API for two user-supplied networks is future work. The current workflow generates the quantized candidate itself.

## Commands

Run commands from the repository root with Python 3.9 or later. The launcher resolves its runtime and script paths relative to its own location.

```bash
python3 refineequiv.py --help
python3 refineequiv.py run --help
python3 refineequiv.py doctor --verifier NNEQUIV
python3 refineequiv.py doctor --verifier ESBMC
```

`doctor` checks the environment, artifact, runtime imports and (for ESBMC) local executable paths. It makes no downloads and does not run a verification problem. Passing these checks does not validate a solver build or establish equivalence.

```bash
python3 refineequiv.py run --verifier NNEQUIV --benchmark iris_4x2 \
  --size 0.01 --property-id 1.01 --timeout 180 --label one-box
python3 refineequiv.py inspect runs/one-box
python3 refineequiv.py cite
```

Omit `--property-id` to use every property at the selected radius. Omit `--label` for a UTC timestamp. Labels name a new directory directly under `runs/`; an existing directory is never reused. `--dry-run` prints the underlying command without checking dependencies, creating a run or validating the selected property against the artifact.

Defaults: ESBMC backend, `iris_4x2`, radius 0.01, weighted objective (CEG4N Eq. 14), NSGA-II, seed 7777, whole-run timeout 1800 seconds, fixed-point encoding and Boolector. The original per-property verifier time limit also applies. The new CLI pins these defaults explicitly; historical scripts retain their own defaults and remain available for reproducing recorded experiments.

## Selecting extensions

| Option | Behavior | Attribution and scope |
|---|---|---|
| `--search nsgaii` | Original bit-width optimizer, default | CEG4N |
| `--search greedy` | Deterministic, monotone per-layer bit-width search | Our extension, evaluated on Iris |
| `--multi-property` | Request multiple ESBMC claim witnesses and replay each | Our integration of ESBMC's option |
| `--pairwise` | One assertion per distinct original/quantized class pair | Our harness variant, Iris's three classes |
| `--witnesses N` | Retry each property up to N times, excluding neighborhoods of spurious witnesses | Our experimental refinement-loop variant |
| `--exclusion-radius R` | L-infinity radius of witness exclusions, default 2^-10 | Used with `--witnesses` |
| `--search-near` | Sample and bisect in float32 inside each neighborhood before exclusion | Our local search; requires `--witnesses` |

Witness and claim options require ESBMC. They are opt-in because they change the refinement procedure. Neighborhood exclusion narrows the domain checked by subsequent solver calls. Local float32 search can find a disagreement there, but finding none is not a proof over the excluded region. See [methodology](METHODOLOGY.md) and [provenance](PROVENANCE.md).

## ESBMC semantics and resources

`--esbmc-encoding fixedbv` uses ESBMC fixed-point arithmetic. `--esbmc-encoding floatbv` selects its IEEE floating-point encoding. The generated C program, ONNX execution and PyTorch float32 reference can have different numerical behavior, especially near decision boundaries. Check the semantics appropriate to your use before drawing conclusions.

The public launcher uses ESBMC 8.5.0 from `.tools/bin` and pins Boolector. Compatibility adjustments remove interval analysis for the fixed-point configuration and adapt output parsing. Comparisons with other versions and solvers remain in the research scripts; see [REPRODUCING](REPRODUCING.md).

The launcher imposes a wall-clock timeout through the existing harness; it does not impose a memory cap. On Linux with a user systemd session, bound the entire process tree with:

```bash
systemd-run --user --scope -p MemoryMax=3G -p MemorySwapMax=0 \
  python3 refineequiv.py run --benchmark iris_4x2 --label bounded-check
```

If user systemd is unavailable, use an appropriate cgroup or host/container limit. Some alternative solver configurations in the research scripts exceeded 26 GB. Reported timing and memory measurements apply only to their recorded configurations.

## Reading results

`inspect` emits a read-only JSON summary of the execution record and the saved upstream statistics. It can read a new run or an existing evidence directory. Paths passed to `inspect` are relative to your current directory. It leaves the original records unchanged and does not issue an equivalence verdict.

| File | Meaning |
|---|---|
| `result.json` | Command, configuration, process exit code, duration and execution status |
| `terminal.log` | Complete combined process output |
| `upstream-output/stats-*/*.json` | Upstream final bit sequences, iteration and failure code |
| `upstream-output/history-*/*.json` | Per-iteration valid and discarded counterexamples |
| `original/`, `quantized/`, `abstractions/` | Generated models and, for ESBMC, verifier programs |

Process exit codes are inherited from the run harness: **0** means execution completed; **124** means its external timeout expired; other nonzero codes indicate an execution error. CLI validation errors use **2**; missing dependencies and unreadable inspection records use **1**. An upstream quantization or verification failure can still accompany process exit code 0.

In upstream statistics, an empty final bit sequence is a quantization failure (`QF`). Otherwise, `failure` is 0 for the loop's reported success (`S`), 1 for verifier timeout (`TO`), and 2 for verification failure (`VF`). The research summary marks `S*` when the final iteration discarded witnesses. Review those histories: the original loop can stop after discarding a spurious witness. Multi-witness runs also require review of exclusions. A reported success alone does not establish float32 equivalence over all the original boxes.

For scientific use, retain the configuration, generated programs, verifier output and histories. Describe the backend, encoding, search and witness options alongside any reported outcome. Read [LIMITATIONS](LIMITATIONS.md) before citing results, and cite the CEG4N method and artifact alongside RefineEquiv.

## Reproducing the historical study

The [reproduction guide](REPRODUCING.md) preserves the original grid commands, evidence replays and extension experiments. Files in `evidence/`, `results/`, `seminar/` and the Portuguese notes retain their historical names. New CLI runs go into ignored `runs/` and do not replace the committed evidence.
