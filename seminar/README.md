# Seminar material (Portuguese)

Reports ("deltas 01–08"), slides and the draft technical note produced for the graduate seminar PGENE601/PPGINF554 (2026). They narrate the work week by week and are kept for traceability; the English documents in `docs/` are the maintained description.

- `latex/` sources (build with `bash scripts/build_latex.sh <file>.tex`, uses Tectonic), `latex/figuras/`, generated `latex/tabelas-d0*/` tables.
- `pdf/` compiled reports and slides; `docx/` the delta-01 report.
- The deltas record the state at the time; where a later delta supersedes an earlier statement, the later one prevails.
- `latex/seminario-final.tex` and the figure `figuras/ufam-brasao.png` use the UFAM logo, which is not covered by the repository licenses (see THIRD_PARTY_NOTICES.md).
- `tools/`: helpers used to produce the reports (terminal-capture scripts that assume a graphical terminal such as Konsole or ttyd, and the delta-01 DOCX generator). They are not needed to reproduce any result.
