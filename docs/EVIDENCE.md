# Evidence guide

`evidence/` holds **verbatim records of executions** that were actually performed. They are kept unmodified so that every number in `results/` and the docs can be traced. Do not edit them; regenerate summaries with the scripts instead.

## Layout

| Folder | Content |
|---|---|
| `table1/` | Table I replication runs (delta 03): one folder per run, `t1-<verifier>-<network>-r<radius>` |
| `delta04/` | Greedy search, seeds, NNEquiv/ESBMC variants. Suffixes: `-greedy`, `-s<seed>`, `-d04`; `-greedy-v1` = first (superseded) greedy rule, kept as a record |
| `delta05/` | ESBMC version comparison, bisection of the artifact's command, `--multi-property` runs |
| `delta06/` | Multi-witness loop, frontier boxes, side-by-side 6.10 vs 8.6, `all-witnesses/` minimal reproducers |
| `final-serial/` | Serial repetition on `iris_10x2` (ESBMC 8.7, seeds 7777/1/2) and 8.8 reproducers |
| `smoke-*`, `visual-*`, `esbmc-1prop*`, `screenshots/` | Smoke tests and terminal captures from the first deltas |
| `selected-inputs/`, `upstream-instructions/` | The three artifact inputs used for the smoke test; copies of the artifact's own README/LICENSE for provenance |
| `*.json`, `*.sha256`, `requirements-freeze.txt` | Artifact checksums, environment freeze, ELF adjustments, tool checksums |

Inside a run folder: `result.json` (command, configuration, status, exit code, duration), `terminal.log`, `abstractions/` (C programs and ESBMC output), `original/` and `quantized/` ONNX, `upstream-output/` (artifact history and statistics).

## Glossary (Portuguese terms in file and column names)

| Term | Meaning |
|---|---|
| `delta NN` | Weekly deliverable NN of the seminar; a stage of the work |
| `rede`, `execucoes`, `testemunhas` | network, runs, witnesses (counterexamples) |
| `espuria(s)` | spurious (a verifier witness that is not a counterexample in float32) |
| `caixa(s)` | input box of a property |
| `bits`, `bits_finais` | final per-layer bit-widths |
| `semente`, `modo` | seed, loop mode (`w1`, `w8`, `w8b`, see `docs/pt/delta06-propriedades.md`) |
| `Concluídas`, `status igual`, `bits iguais` | completed, status equal, bits equal (output of `summarize_table1.py`) |

## Path normalization

The original runs recorded the absolute paths of the machines they ran on (user home directories, project folders). Before publication these were rewritten mechanically, in every text file and inside the gzipped files under `evidence/`, `tests/fixtures/` and `logs/`:

- any project checkout directory, e.g. `/home/<user>/.../<project>` or `/Users/<user>/.../<project>` → `<PROJECT_ROOT>`
- any other occurrence of a home directory → `<HOME>`

Nothing else in these files was changed (no numbers, timings, verdicts, counterexamples or program text); the transformation is a plain string substitution and can be audited against the original private archive. Consequences: absolute paths in logs are placeholders, not real locations, and byte-level checksums of those files differ from the original private archive. The host name in `logs/host-environment.log` became `<HOSTNAME>`; operating-system and hardware descriptions remain as recorded (they are needed to interpret timings). A scan for keys, tokens and URLs with credentials found none.

## Size

The evidence tree is about 60 MB. If it grows, move bulk logs to a Zenodo deposit and keep checksums here.
