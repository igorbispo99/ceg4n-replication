# Provenance and attribution

RefineEquiv builds on CEG4N. This page separates what is the original authors' work from what we reused, adapted or added. Where provenance could not be established, it says so.

## Project identity

The project began as `ceg4n-replication` and is now presented as **RefineEquiv**, an extension of CEG4N for practical neural network equivalence workflows. The name combines refinement and equivalence. The existing repository URL, upstream module names, historical reports and execution evidence retain their names for traceability. The rebranding adds a user-facing CLI and usage documentation; it does not change the original method's attribution, the recorded experiments or third-party licenses. RefineEquiv's additions are maintained by Igor Bispo. The new identity implies no endorsement by the CEG4N authors.

## 1. Original work being replicated

| Item | Source | Status here |
|---|---|---|
| CEG4N method, algorithm, equations, experiments | Matos Jr. et al., IEEE TCAD 43(4), 2024, DOI 10.1109/TCAD.2023.3335313; preprint arXiv:2207.04231 (preprint authors: João Batista P. Matos, Iury Bessa, Edoardo Manino, Xidan Song, Lucas C. Cordeiro) | Not ours. Cited throughout. |
| Reference implementation and data (CEG4N, `nnequiv`, `nnenum`, ONNX networks, property JSON) | Zenodo record [10.5281/zenodo.7126601](https://zenodo.org/records/7126601) (v2, 2022-09-29), file `ceg4n-experiments.zip`, 42 347 035 bytes, SHA-256 `5ae00031f93139285578c9f227fa637036068ac161a3aa5007933baba2749306` | **Not redistributed.** Downloaded by `scripts/fetch_artifact.py`, which refuses a different checksum. Unpacked into `vendor/` (git-ignored) and never modified on disk. |
| Earlier artifact (v1) | Zenodo [10.5281/zenodo.6791964](https://zenodo.org/record/6791964) (FoMLAS 2022) | Not used. |

Facts about the artifact that affect how far it can stand for the TCAD paper:

- The Zenodo deposit (2022-09-29) **predates** the TCAD publication (2024). We treat it as the artifact the paper links to (Section V-B4 of the paper points to this record), not as proof that it contains every extension of the 2024 version.
- The ZIP is not a Git checkout, so the authors' commit is unknown. The README inside points to `github.com/matosjr/ceg4n-experiments`, which we could not reach over HTTPS or SSH when we tried (October 2026). That README also refers to `make` targets and a Docker setup that the ZIP does not contain.
- The Zenodo record is labelled CC BY 4.0; the `LICENSE` file inside the ZIP is MIT (copyright 2022 João Batista Pereira Matos Júnior). See `THIRD_PARTY_NOTICES.md`.

## 2. Components and how they were obtained

| Component | Role | How it enters this repo |
|---|---|---|
| CEG4N, nnequiv, nnenum (authors' artifact) | Method and NNEquiv verifier | Downloaded, unmodified. `libs/nnenum` carries Stanley Bak's copyright headers (it is derived from his *nnenum*); no license file for it ships in the ZIP. |
| ESBMC 8.5.0 (main), 6.10, 7.0, 8.3–8.8 (comparisons) | C bounded model checker used as verifier | Official release binaries downloaded by `scripts/install_tools.sh` and `scripts/install_esbmc_versions.sh`; SHA-256 checked for the main version. Not redistributed. The ESBMC version used by the paper's experiments was not confirmed; we did not assume it. |
| onnx2c (commit `271d0e5`) and Protobuf 21.12 | ONNX to C conversion needed by the ESBMC path | Built from source by `scripts/build_onnx2c.sh`. Not redistributed. |
| Python 3.9.25, pinned wheels (`evidence/requirements-freeze.txt`), CPU builds of PyTorch | Runtime | Resolved by `uv`. This is not the authors' historical environment. |
| Tectonic 0.17.0, ttyd 1.7.7 | Building the Portuguese reports and terminal screenshots | Optional; downloaded with checksums. |

## 3. Our contributions, by category

**A. Reused as is (no change):** all CEG4N, NNEquiv and nnenum source code; networks, properties, the `weighted` objective (1000 generations, Eq. 14), population settings, the per-property 20 min limit and the quantization mapping.

**B. Adapted (compatibility only; `scripts/ceg4n_compat.py`, `scripts/launch_ceg4n_api.py`, `scripts/fix_elf_stack.py`).** Applied in memory at run time; `vendor/` stays byte-identical.

| Adjustment | Why | Scientific consequence |
|---|---|---|
| Drop `--interval-analysis` (ESBMC 8.5/8.6 abort with `irep2_cast_error` on `--interval-analysis --fixedbv`; fixed in 8.7, esbmc/esbmc#10774) | Make ESBMC 8.5.0 run | Interval analysis is an optimisation. With 8.7, the delta-07 runs on the three networks gave identical results and counterexamples with and without it. Runs on 8.5/8.6 never used it. |
| Pin `--boolector` | From 8.3 the default solver is Bitwuzla, which exceeded 27 GB on these programs | Differs from the default of the artifact's original ESBMC; solvers were not compared (infeasible with 20 min limits). |
| Merge ESBMC stderr into stdout; read the last float literal of each trace line; keep one line per value block | ESBMC 8.x prints the verdict to stderr and formats fixed-point values differently from what the artifact's parser expects | Parsing only, no change to verdicts. Tested against recorded ESBMC output (`tests/fixtures/`). |
| Remove `PF_X` from the `GNU_STACK` header of PyTorch 1.11 / ONNX Runtime 1.12 shared objects inside `.venv` | These wheels fail to load on current Linux | Loader flag only; hashes before and after are in `evidence/*elf*.json`. |
| Harness `launch_ceg4n_api.py` with objective `weighted`, seed 7777 | The artifact's CLI hard-codes the `gpfq` objective and `/tmp` paths | The paper's weighted objective is used. The CLI path was run only for the smoke test. |

**C. Newly written by us (extensions beyond the paper, not part of the replicated study):** the greedy bit-width search (`scripts/greedy_search.py`); independent falsification by sampling and bisection (`scripts/falsify.py`); ESBMC version comparison and bisection (`compare_esbmc_versions.py`, `bisect_esbmc.py`, `side_by_side_esbmc.py`); the multi-witness refinement loop that excludes the neighbourhood of a spurious witness, with optional float32 local search (`witness_loop` in `ceg4n_compat.py`); summaries, table generators, evidence archivers; the test suite; the Portuguese reports.

**User-facing tooling added for RefineEquiv:** `refineequiv.py` provides dependency checks, explicit run configuration, command previews, citation display and read-only inspection of saved runs. It delegates numerical execution to `scripts/run_smoke.py` and `scripts/launch_ceg4n_api.py`. Its defaults explicitly select the weighted objective, NSGA-II, seed 7777 and (for ESBMC) fixed-point encoding with Boolector; historical script defaults are preserved. Its supported input choices reflect the Iris validation scope. This wrapper contributes usability without replacing the CEG4N algorithm or establishing a new equivalence guarantee.

**D. Provenance not established:** the exact ESBMC version and solver of the paper's experiments; the upstream commit of the artifact; whether the Zenodo v2 code equals the code behind every number in the TCAD version. We did not guess.

## 4. Deviations from the original study

See [METHODOLOGY.md](METHODOLOGY.md#deviations-from-the-original-setup).

## 5. Independence and acknowledgements

**Relationship to the original authors (disclosure).** The seminar in which this work was presented was taught by Prof. Lucas C. Cordeiro, who is also the last author of the replicated paper and a lead developer of ESBMC, the verifier used here. He is not an author of this repository. The seminar reports credit to him three suggestions that shaped the extensions: compare ESBMC versions, try `--multi-property`, and report the `irep2_cast_error` to the ESBMC developers. Consequently **this replication was not independent of the original research group**: the replicator was a student in the course taught by one of the original authors, who also guided parts of the analysis. Readers should weigh the results accordingly. The core replication (Table I with the unmodified artifact) followed the authors' public artifact and was not tuned.

The original authors have not reviewed this repository.
