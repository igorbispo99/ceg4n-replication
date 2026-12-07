# RefineEquiv

**Neural network equivalence workflows, built on CEG4N.**

RefineEquiv brings the CEG4N quantization-and-verification loop into a practical tool with repeatable setup, ESBMC compatibility adjustments, alternative bit-width search, and counterexample analysis. Use it to search for quantized networks that preserve an original network's top-1 predictions within specified input boxes, and to inspect the records of those checks.

RefineEquiv is an **extension and evolution of CEG4N**, created by **João Batista P. Matos Jr., Iury Bessa, Edoardo Manino, Xidan Song and Lucas C. Cordeiro**. Their method, implementation and public research artifact provide the foundation for this tool. Our additions build on that work; please cite both RefineEquiv and the original [paper](https://doi.org/10.1109/TCAD.2023.3335313) and [artifact](https://zenodo.org/records/7126601).

The name combines *refinement* and *equivalence*. The repository began as `ceg4n-replication`; its replication evidence remains part of the project. The GitHub address and historical filenames retain that name so existing links and records continue to work.

## What you can do

| Workflow | Foundation and additions |
|---|---|
| Quantize a network and check top-1 agreement inside input boxes | CEG4N's counterexample-guided loop, quantization mapping and NSGA-II search; ESBMC or NNEquiv backend |
| Run the artifact with ESBMC 8.x | Our compatibility adjustments for flags, solver selection and trace parsing |
| Try deterministic bit-width refinement | Our alternative greedy search (`--search greedy`) |
| Investigate spurious counterexamples | Our optional multi-witness loop and local float32 search (`--witnesses`, `--search-near`) |
| Inspect and replay execution evidence | Our run harness, dependency checks, saved logs, summaries and replay tests |

**Current supported workflow:** the three Iris networks (`iris_4x2`, `iris_10x2`, `iris_15x2`) and input-box radii 0.01, 0.03 and 0.05. The tool generates quantized candidates from the artifact's original networks. Checking arbitrary user-supplied ONNX pairs is not yet exposed by this interface. The greedy and multi-witness extensions have been evaluated on Iris and remain exploratory; broader performance or verification guarantees have not been established.

## Get started

Linux x86-64 (including WSL2), with `git`, `curl`, `unzip`, `cmake`, a C++ compiler, `python3` and [uv](https://docs.astral.sh/uv/) 0.13.1. Setup uses local directories and needs no `sudo`.

```bash
git clone https://github.com/igorbispo99/ceg4n-replication.git
cd ceg4n-replication
bash scripts/bootstrap.sh       # pinned Python environment and checksum-verified CEG4N artifact
python3 refineequiv.py --help
python3 refineequiv.py doctor --verifier NNEQUIV

# First run: original CEG4N search, NNEquiv backend
python3 refineequiv.py run --verifier NNEQUIV --benchmark iris_4x2 --label first-check
python3 refineequiv.py inspect runs/first-check
```

The launcher uses only the Python standard library and selects `.venv/bin/python` for the computational runtime. Run it from a source checkout; no separately published package is required. The upstream artifact is downloaded as a dependency into ignored `vendor/`, with its source preserved on disk.

For ESBMC:

```bash
bash scripts/install_tools.sh    # pinned ESBMC binary (also installs the report tool Tectonic)
bash scripts/build_onnx2c.sh     # ONNX-to-C converter and Protobuf (~10 min)
python3 refineequiv.py doctor
python3 refineequiv.py run --benchmark iris_4x2 --label esbmc-check
```

The ESBMC workflow defaults to `fixedbv` with Boolector, matching the documented replication configuration. Fixed-point and float32 semantics differ. Use the memory-limit instructions and result interpretation guide in [docs/USAGE.md](docs/USAGE.md) for verification runs.

To try our extensions:

```bash
python3 refineequiv.py run --verifier NNEQUIV --search greedy --label greedy-check
python3 refineequiv.py run --witnesses 8 --search-near --label witness-check
```

Each run creates a fresh `runs/<label>/` containing `result.json`, `terminal.log`, generated models and upstream statistics/history. Existing run directories are preserved. `--dry-run` prints the exact underlying command without starting a run.

**Interpret results carefully:** exit code 0 means the process finished. An upstream success status is relative to the selected verifier semantics and refinement configuration; discarded witnesses and excluded neighborhoods require review. Sampling that finds no counterexample does not prove equivalence. See [usage and result interpretation](docs/USAGE.md#reading-results) and [limitations](docs/LIMITATIONS.md).

## CEG4N foundation and RefineEquiv additions

The original authors contributed the CEG4N method and algorithm, reference implementation, benchmark networks and properties. CEG4N combines search-based quantization with equivalence verification and feeds counterexamples back into bit-width refinement. RefineEquiv retains that foundation and adds compatibility, search and witness-handling options, execution tooling and evidence analysis.

| Category | Source |
|---|---|
| Original method and research | Matos Jr. et al., *Counterexample Guided Neural Network Quantization Refinement*, IEEE TCAD 43(4):1121–1134, 2024. [DOI](https://doi.org/10.1109/TCAD.2023.3335313), [preprint](https://arxiv.org/abs/2207.04231) |
| Original implementation and benchmark data | João Batista Pereira Matos Júnior, CEG4N experiments artifact v2, 2022. [Zenodo](https://zenodo.org/records/7126601) |
| Adaptations and extensions in this repository | Igor Bispo; detailed component attribution in [docs/PROVENANCE.md](docs/PROVENANCE.md) |

The original artifact is downloaded with a pinned SHA-256. Runtime adjustments are applied in memory; upstream files and license notices are preserved. Derived networks, generated programs and run outputs in `evidence/` retain their upstream provenance. [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) records the applicable third-party notices.

This project began in a seminar taught by Lucas C. Cordeiro, a CEG4N author, whose suggestions informed parts of the extensions. The original authors have not reviewed this repository. The full relationship and acknowledgements are disclosed in [docs/PROVENANCE.md](docs/PROVENANCE.md#5-independence-and-acknowledgements). The new name identifies this extension; it does not imply authorship of the original method or endorsement by its authors.

## Validation and research history

The repository preserves a replication of the Iris portion of Table I: 18 runs, with 16/18 final statuses and 12/18 final bit-width vectors matching the paper. These results describe the recorded environment and configurations. The extensions add targeted experiments on search, seeds, verifier versions and witness behavior; they do not establish general superiority over CEG4N.

```bash
.venv/bin/python -m pytest tests   # replay and consistency checks on committed evidence
```

[Recorded results](docs/REPLICATION_RESULTS.md) · [Reproduction guide](docs/REPRODUCING.md) · [Methodology](docs/METHODOLOGY.md) · [Limitations](docs/LIMITATIONS.md) · [Relationship diagrams](docs/RELATION_TO_CEG4N.md)

## Repository map

| Path | Content |
|---|---|
| `refineequiv.py` | User-facing CLI: `doctor`, `run`, `inspect`, `cite` |
| `scripts/` | Existing execution harness, compatibility layer, greedy search and research utilities |
| `tests/` | CLI checks, counterexample replay, evidence consistency and refinement-loop tests |
| `evidence/`, `results/` | Preserved execution records and derived research tables; [evidence guide](docs/EVIDENCE.md) |
| `docs/` | Usage, provenance, methodology, results and reproduction guides |
| `docs/pt/`, `seminar/` | Historical Portuguese notes, weekly reports, slides and LaTeX sources |
| `LICENSES/`, `THIRD_PARTY_NOTICES.md` | Licensing and third-party attribution |

“Delta” in historical filenames means a weekly seminar increment. Those names and the original Portuguese table headers remain traceable through the [evidence glossary](docs/EVIDENCE.md).

## Citation, license and contributions

Use [CITATION.cff](CITATION.cff), or `python3 refineequiv.py cite`, and **also cite the CEG4N paper and artifact** listed there. Attribution corrections and contributions are welcome: [CONTRIBUTING.md](CONTRIBUTING.md) · [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

Code contributed to this repository: [MIT](LICENSE). Documentation and data contributed to this repository: [CC BY 4.0](LICENSES/CC-BY-4.0.txt). Third-party and derived material retains its applicable terms: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
