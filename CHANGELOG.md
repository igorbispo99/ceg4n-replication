# Changelog

Dates are the days the work was recorded. "Delta" = weekly stage of the seminar.

## 0.2.0-dev (unreleased)

- Rebranded the project as **RefineEquiv**, a practical neural network equivalence tool extending CEG4N. Retained explicit credit for Matos Jr., Bessa, Manino, Song and Cordeiro, the original paper, implementation and artifact. Updated citation metadata, contribution guidance and provenance; repository URLs and historical filenames remain unchanged.
- Added `refineequiv.py` with `doctor`, `run`, `inspect` and `cite` commands. It wraps the existing harness with explicit configuration, command previews, input validation and preservation of existing run directories. The default ESBMC configuration uses the weighted objective, NSGA-II, seed 7777, fixed-point encoding and Boolector.
- Added `docs/USAGE.md` covering setup, supported Iris workflows, our optional extensions, saved outputs and numerical/verification limitations. The README now leads with tool usage and a clear division between the CEG4N foundation and RefineEquiv additions.
- Historical computational scripts, upstream source, committed execution evidence and recorded research results are preserved.
- Validated on 2026-12-07 in the existing Linux environment: `pytest tests -q` (**386 passed, 13 optional re-execution tests skipped**), Ruff, CFF schema validation and local documentation links. Three new CLI runs completed: NNEquiv/NSGA-II on `iris_4x2` property 1.01, NNEquiv/greedy on its three radius-0.01 boxes, and ESBMC/NSGA-II on property 1.01 under a 3 GiB memory cap. Records are retained under ignored `runs/refineequiv-validation-*`; these are workflow checks, not broader equivalence or performance claims.

## 0.1.2 (2026-12-02)

- Added `docs/RELATION_TO_CEG4N.md` with four diagrams (who did what; the original CEG4N cycle; the same cycle with our additions marked; from runs to reported numbers) and an overview diagram in the README. Mermaid syntax validated with Mermaid's parser.
- Reworded the README, results and limitations so that observations beyond Table I are presented as observations from our setting, not verdicts; the study is now described as a replication and extension. No result changed.
- Normalised all text files to LF (`.gitattributes`: `* text=auto eol=lf`); the artifact's own files in `evidence/upstream-instructions/` are restored byte for byte from the Zenodo archive and excluded from conversion.

## 0.1.1 (2026-12-02)

- CI found that 6 replay tests (`iris_4x2`, r = 0.05, NNEquiv, margin about 1.3e-6) give the opposite class on a GitHub runner CPU. They are now reported as `xfail` when the original's margin is below 1e-5 and both runtimes tie with the quantized network; every other replay stays strict. Documented in `docs/LIMITATIONS.md`. No code under `scripts/` changed.

## 0.1.0: first public release (2026-12-02)

- Reorganised for public release: result tables moved to `results/`, seminar reports and slides to `seminar/`, Portuguese working notes to `docs/pt/`.
- Added English documentation (README, METHODOLOGY, REPLICATION_RESULTS, PROVENANCE, REPRODUCING, EVIDENCE, LIMITATIONS, DEFECTS_REPORTED), LICENSE (MIT), CC BY 4.0 text, THIRD_PARTY_NOTICES, CITATION.cff, CONTRIBUTING, CODE_OF_CONDUCT, issue/PR templates, CI.
- Removed from the public tree (kept in the private archive): course documents, third-party paper PDFs, an AI-assistant working transcript, the narrated video and its generator.
- Anonymised evidence: absolute paths of the original machines replaced by `<PROJECT_ROOT>` / `<HOME>` in ~1,300 files (see `docs/EVIDENCE.md`).
- Portability: `ceg4n_compat.memory_limit/timed_prefix/pin_prefix/available_cpus` replace hard-wired `systemd-run`, `/usr/bin/time`, `taskset` and a `--cpus 10-21` default (fall back with a warning); `mac_time.py` renamed `portable_time.py`; desktop-specific capture scripts and the delta-01 DOCX generator moved to `seminar/tools/`.
- Seminar sources/PDFs: repository URLs of the private repo replaced (`seminario-final`, technical note rebuilt with Tectonic; the `delta-01` PDF could not be rebuilt because `figuras/ceg4n-nnequiv.jpg` was never committed, so only its hyperlink annotation was removed; its `.tex` source is updated).
- Code: removed 4 unused imports in `scripts/`; updated path constants for the new layout. **No change to numerical behaviour, protocols or reported results.**
- Validated on 2026-12-02 from a fresh copy of the public tree (WSL2 Ubuntu, x86-64): `bootstrap.sh` (exit 0), `install_tools.sh` (ESBMC 8.5.0 and Tectonic checksums OK), `ruff check scripts tests` (clean), `pytest tests` (**365 passed, 13 skipped**, 9 s), `summarize_table1.py` (**18/18; status equal 16; bits equal 12**).
- **Not validated for this release:** `build_onnx2c.sh`, the 13 `--slow` re-execution tests, any ESBMC/NNEquiv re-run, the GitHub Actions workflow (needs the repo on GitHub), LaTeX rebuilds after the `output/` to `seminar/` move.

## Delta 08, 07, 06, 05, 04, 03, 02, 01 (2026-10-18 to 2026-12-01)

Recorded in the Portuguese reports under `seminar/pdf/` and summarised in `docs/REPLICATION_RESULTS.md`.
