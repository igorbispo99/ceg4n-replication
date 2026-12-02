# CEG4N replication study

A **replication and critical re-examination** of

> J. B. P. Matos Jr., I. Bessa, E. Manino, X. Song, L. C. Cordeiro. *Counterexample Guided Neural Network Quantization Refinement.* IEEE Transactions on Computer-Aided Design of Integrated Circuits and Systems (TCAD) 43(4):1121–1134, 2024. DOI [10.1109/TCAD.2023.3335313](https://doi.org/10.1109/TCAD.2023.3335313). Preprint: [arXiv:2207.04231](https://arxiv.org/abs/2207.04231).

CEG4N quantizes a neural network layer by layer and uses a verifier (ESBMC, a bounded model checker for C, or NNEquiv) to check that the quantized network stays equivalent to the original inside input boxes. Each counterexample refines the search for the next bit-widths.

## What this repository is, and is not

**It is a replication study, and not an independent one:** the replicator took the course taught by one of the original authors (see [docs/PROVENANCE.md](docs/PROVENANCE.md#5-independence-and-acknowledgements)). The method, the algorithm, the benchmark networks, the properties and the reference implementation belong to the original authors. We did not design CEG4N and claim no ownership of it. The original code is *not* copied into this repository: it is downloaded from the authors' Zenodo artifact and checked against a pinned SHA-256.

**What we did:**

1. Ran the authors' artifact on the Iris part of Table I (3 networks × 3 radii × 2 verifiers = 18 runs) and compared every row with the paper: [docs/REPLICATION_RESULTS.md](docs/REPLICATION_RESULTS.md).
2. Added small, documented in-memory compatibility adjustments so the artifact runs with ESBMC 8.x (the artifact targets an older ESBMC): [docs/PROVENANCE.md](docs/PROVENANCE.md).
3. Went beyond the paper in clearly labelled **extensions**: an alternative greedy bit-width search, a seed study, a comparison of ESBMC versions 6.10 to 8.8, an analysis of spurious counterexamples, and a multi-witness variant of the refinement loop. These are *our additions*, not part of the original study.

**Headline outcomes** (caveats and exact configurations are in the docs):

| Question | Outcome |
|---|---|
| Does the artifact reproduce Table I (Iris)? | 18/18 runs completed; final status equal to the paper in 16/18; final bit-widths equal in 12/18. |
| Are the reported successes correct? | In our analysis, for radius 0.05 the property box "2.05" contains the original network's decision boundary, and every success reported there (ours and 5 of the paper's) is refuted by a float32 counterexample search. This is our finding; the original authors have not confirmed it. |
| Where do spurious witnesses come from? | ESBMC `--fixedbv` evaluates the networks in fixed point with 16 fractional bits, which differs from float32 by about 1.6e-4 to 6.5e-4; the spurious points lie within that margin. |
| Do newer ESBMC versions change the verdicts? | Same verdicts for 6.10 and 8.6 with equal options on the compared programs. We hit ESBMC defects, listed in [docs/DEFECTS_REPORTED.md](docs/DEFECTS_REPORTED.md). |

Read [docs/LIMITATIONS.md](docs/LIMITATIONS.md) before citing any number: everything is Iris-only, mostly a single seed, and run on a few machines.

## Quick start

Linux x86-64 (WSL2 works), no `sudo` needed. Requires `git`, `curl`, `unzip`, `cmake`, a C++ compiler, `python3` and [uv](https://docs.astral.sh/uv/) 0.13.1.

```bash
git clone https://github.com/igorbispo99/ceg4n-replication.git && cd ceg4n-replication
bash scripts/bootstrap.sh        # Python 3.9.25 env, pinned deps, authors' artifact from Zenodo (checksum-verified)
bash scripts/install_tools.sh    # ESBMC 8.5.0 and Tectonic into .tools/bin, SHA-256 verified
bash scripts/build_onnx2c.sh     # onnx2c + Protobuf into .tools/bin (~10 min)
.venv/bin/python -m pytest tests # fast suite on the committed evidence
.venv/bin/python scripts/summarize_table1.py   # "Concluídas: 18/18; status igual: 16; bits iguais: 12"
```

Re-running experiments (hours) and every extension: [docs/REPRODUCING.md](docs/REPRODUCING.md).

## Repository map

| Path | Content |
|---|---|
| `scripts/` | Drivers, compatibility patches (`ceg4n_compat.py`), greedy search, summaries and table generators |
| `tests/` | pytest suite: replays committed counterexamples on the networks, checks evidence consistency, tests the patched loop |
| `evidence/` | Verbatim records of executed runs (logs, generated C, ONNX, ESBMC output). See [docs/EVIDENCE.md](docs/EVIDENCE.md) |
| `results/` | Aggregated CSV tables derived from the evidence (paper values, replication, extensions) |
| `docs/` | Methodology, results, provenance, limitations, reproduction guide. `docs/pt/` keeps the original Portuguese working notes |
| `seminar/` | Portuguese weekly reports ("deltas 01–08"), slides and LaTeX sources produced for a graduate seminar |
| `LICENSES/`, `THIRD_PARTY_NOTICES.md` | Licenses and third-party attributions |

"Delta" is a historical term: the work was delivered as weekly increments (deltas 01–08) of a graduate seminar (PGENE601/PPGINF554). File and column names in `results/` and `evidence/` keep that vocabulary and some Portuguese headers; [docs/EVIDENCE.md](docs/EVIDENCE.md) has a glossary.

## How to cite

See [CITATION.cff](CITATION.cff). **Also cite the original paper and the original artifact**; both are listed in that file.

## License

Original code: [MIT](LICENSE). Original documentation and data: [CC BY 4.0](LICENSES/CC-BY-4.0.txt). Third-party material (the CEG4N artifact, ESBMC, onnx2c, NNEquiv/nnenum) keeps its own terms: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Contributing and conduct

[CONTRIBUTING.md](CONTRIBUTING.md) · [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Corrections to our reading of the original work are especially welcome: open an issue.
