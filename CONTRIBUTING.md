# Contributing

Thanks for your interest in **RefineEquiv**, a practical tool extending CEG4N. Contributions can improve the tool's usability, supported verification workflows and evidence quality. Re-runs and corrections to our reading of the original work remain valuable.

## Ways to help

- **Replication reports.** Ran something and got different numbers? Open an issue using the *Replication report* template with your platform, `result.json` and `terminal.log`.
- **Corrections.** If we misdescribe the original paper or artifact, tell us where, with a reference. Attribution or licensing problems are treated as bugs.
- **Code and documentation fixes.** Pull requests are welcome, small and focused.
- **Tool workflows.** Improve the CLI and diagnostics, or propose additional model/property support with explicit numerical semantics and validation evidence.

## Ground rules

1. **Do not change experimental behaviour silently.** Anything that alters numerical behaviour, evaluation protocol or reported results (the compatibility patches, search, seeds, limits) needs an issue first, an explanation in `docs/METHODOLOGY.md` / `docs/PROVENANCE.md`, and tests.
2. **Evidence is append-only.** Files under `evidence/` are records of executions. Do not edit them; add a new run instead and regenerate `results/` with the scripts.
3. **Never modify `vendor/`** (the authors' artifact). Adjustments are applied in memory in `scripts/ceg4n_compat.py`.
4. **Keep provenance honest.** Mark each new component as reused, adapted or new in `docs/PROVENANCE.md`. Do not claim novelty for the original method.
   Credit CEG4N and its authors in user-facing descriptions. Describe improvements with their evaluated scope; the RefineEquiv name identifies this extension and implies no upstream endorsement.
5. **No large artifacts, environments, caches or credentials** in Git (`.gitignore` lists them).
6. Commit messages: no AI co-author trailers (`AGENTS.md`); enable the guard with `git config --local core.hooksPath .githooks`.

## Development

```bash
bash scripts/bootstrap.sh
.venv/bin/python -m pip install ruff   # or: uv pip install --python .venv/bin/python ruff
.venv/bin/python -m ruff check refineequiv.py scripts tests   # gate used by CI: syntax errors and pyflakes problems
.venv/bin/python -m pytest tests               # fast suite
```

The existing scripts are compact and were kept as executed. New code should be readable and documented; we do not reformat old files wholesale, so diffs stay reviewable and the executed code stays traceable.

## Licensing of contributions

By contributing you agree that your code is released under the MIT license and your documentation/data under CC BY 4.0, as in `README.md`.

Conduct: see [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
