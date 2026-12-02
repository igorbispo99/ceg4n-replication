# Upstream defects found while replicating

Reported to the ESBMC project from this work. The report texts (as filed or drafted) are in `docs/pt/`.

| Issue | Summary | Affected | State when last checked |
|---|---|---|---|
| [esbmc/esbmc#10774](https://github.com/esbmc/esbmc/issues/10774) | `irep2_cast_error` (exit 70) on `--interval-analysis --fixedbv`, even for an empty program that includes `<math.h>`. Cause identified: `remainder()` and `fmod()` in the libm models become `ieee_rem2t`, whose simplification assumes floating point. | 8.5.0, 8.6.0 | Closed; fix released in 8.7 (checked 2026-11-21: the minimal program and the CEG4N programs run). |
| [esbmc/esbmc#10913](https://github.com/esbmc/esbmc/issues/10913) | `--all-witnesses --boolector` aborts after the first witness (`boolector_push: incremental usage has not been enabled`). | 8.3 to 8.7 | Not re-checked for this release. |
| [esbmc/esbmc#11249](https://github.com/esbmc/esbmc/issues/11249) | `--all-witnesses` aborts, with any solver, on a 2-D array read with a symbolic index (the shape of the CEG4N harness). | 8.7, 8.8 | Filed 2026-11-29; not re-checked for this release. |

Drafts: `docs/pt/delta07-correcao-esbmc-10774.md`, `docs/pt/delta07-issue-all-witnesses-boolector.md`, `docs/pt/issue-all-witnesses-2d-array.md`. Minimal reproducers: `evidence/delta06/all-witnesses/` and `evidence/final-serial/all-witnesses-8.8/`.
