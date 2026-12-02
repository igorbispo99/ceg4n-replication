#!/usr/bin/env python3
"""Copy the delta 06 work files from runs/ into evidence/delta06/, compactly.

  lado-a-lado/<case>/<config>/prop_*  record (.json) and ESBMC output (.stdout.gz, .stderr) of every call of
                                      scripts/side_by_side_esbmc.py; tempos/ the same for its timing pass, and
                                      tempos/reteste/ the manual rerun of the call whose /usr/bin/time was off
  all-witnesses/                      native --all-witnesses on the delta 05 harness (8.3, 8.4, 8.6)
  all-witnesses/minimos/              the small programs used to isolate the Boolector abort
  exclusao/                           one ESBMC call on the delta 05 harness with a spurious witness excluded
  caixas/<case>/<version>-<mode>/     the witness loop on the fixed boundary boxes (scripts/frontier_boxes.py):
                                      program and ESBMC output of every call (main_2_05-k*.c, k*.txt, k*.time),
                                      eventos.jsonl and resultado.json
  <label>/                            CEG4N runs of scripts/run_delta06.py (run_smoke.py layout); ESBMC outputs gzipped
The harnesses are those of evidence/delta05/harness. Existing files are never overwritten."""
import gzip, pathlib, shutil

root = pathlib.Path(__file__).resolve().parents[1]
dest = root/'evidence/delta06'


def copy(src, dst, compress=False):
    if dst.exists():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if compress:
        with src.open('rb') as f, dst.open('wb') as raw, gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0) as g:
            shutil.copyfileobj(f, g)
    else:
        shutil.copy2(src, dst)


work = root/'runs/d06-lado'
for area, name in [('out', 'lado-a-lado'), ('tempo', 'tempos')]:
    for f in sorted((work/area).rglob('prop_*')):
        if not f.with_suffix('.json').exists():
            continue  # call still running (or interrupted): its output is not final
        rel = f.relative_to(work/area)
        if f.suffix in ('.json', '.stderr'):
            copy(f, dest/name/rel)
        elif f.suffix == '.stdout':
            copy(f, dest/name/rel.with_suffix('.stdout.gz'), compress=True)
for src, name in [(root/'runs/d06-all-witnesses', 'all-witnesses'), (root/'runs/d06-exclusao', 'exclusao'),
                  (work/'reteste', 'tempos/reteste'),
                  (root/'runs/d06-all-witnesses-minimos', 'all-witnesses/minimos')]:
    for f in sorted(src.glob('*')) if src.exists() else []:
        if f.is_file():
            big = f.suffix == '.txt' and f.stat().st_size > 200_000
            copy(f, dest/name/(f.name + '.gz' if big else f.name), compress=big)
for loop in sorted((root/'runs/d06-caixas').glob('*/*')):
    if not (loop/'resultado.json').exists():
        continue
    for f in sorted(loop.glob('*')):
        if f.name in ('original.h', 'quantized.h'):
            continue  # copies of evidence/delta05/harness/<case>/
        big = f.suffix == '.txt' and f.stat().st_size > 200_000
        copy(f, dest/'caixas'/loop.relative_to(root/'runs/d06-caixas')/(f.name + ('.gz' if big else '')), compress=big)
for run in sorted((root/'runs').glob('d06-esbmc-*')):
    if not (run/'result.json').exists():
        continue
    for f in sorted(run.rglob('*')):
        if f.is_file():
            big = f.name.endswith('-output.txt')  # full ESBMC traces; terminal.log stays readable
            copy(f, dest/run.name/(str(f.relative_to(run)) + ('.gz' if big else '')), compress=big)
print(sum(1 for f in dest.rglob('*') if f.is_file()), 'arquivos em', dest.relative_to(root))
