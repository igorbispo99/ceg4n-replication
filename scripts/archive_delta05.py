#!/usr/bin/env python3
"""Copy the delta 05 work files from runs/ into evidence/delta05/, compactly.

  harness/<case>/                  C programs given to ESBMC (onnx2c networks, upstream and pairwise harnesses)
  versoes/<case>/<config>/prop_*   record (.json) and ESBMC output (.stdout.gz, .stderr) of every call
  tempos/<case>/<config>/prop_*    the same for the pinned timing pass
  bisseccao/<version>-<options>/   release bisection (scripts/bisect_esbmc.py)
  extra/                           single trials: --all-witnesses and --floatbv on property 2.05
  <label>/                         CEG4N runs with ESBMC 8.6 and --multi-property (run_smoke.py layout)
Existing files are never overwritten."""
import gzip, pathlib, shutil

root = pathlib.Path(__file__).resolve().parents[1]
work = root/'runs/d05-versoes'
dest = root/'evidence/delta05'


def copy(src, dst):
    if dst.exists():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix == '.stdout':
        with src.open('rb') as f, dst.open('wb') as raw, gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0) as g:
            shutil.copyfileobj(f, g)
    else:
        shutil.copy2(src, dst)


for f in sorted((work/'harness').rglob('*')):
    if f.is_file():
        copy(f, dest/'harness'/f.relative_to(work/'harness'))
for area, name in [('out', 'versoes'), ('tempo', 'tempos')]:
    for f in sorted((work/area).rglob('prop_*')):
        if not f.with_suffix('.json').exists():
            continue  # call still running (or interrupted): its output is not final
        if f.suffix in ('.json', '.stderr'):
            copy(f, dest/name/f.relative_to(work/area))
        elif f.suffix == '.stdout':
            copy(f, dest/name/f.relative_to(work/area).with_suffix('.stdout.gz'))
for f in sorted((root/'runs/d05-bisseccao').rglob('*')):
    if f.is_file() and (f.parent/'record.json').exists():
        copy(f, dest/'bisseccao'/f.relative_to(root/'runs/d05-bisseccao'))
for f in sorted((root/'runs/d05-extra').rglob('*')):
    if f.is_file():
        copy(f, dest/'extra'/f.relative_to(root/'runs/d05-extra'))
for run in sorted((root/'runs').glob('t1-esbmc-*-v86-*')):
    if (run/'result.json').exists():
        for f in sorted(run.rglob('*')):
            if f.is_file():
                copy(f, dest/run.name/f.relative_to(run))
print(sum(1 for f in dest.rglob('*') if f.is_file()), 'arquivos em', dest.relative_to(root))
