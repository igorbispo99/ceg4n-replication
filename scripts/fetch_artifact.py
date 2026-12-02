#!/usr/bin/env python3
"""Download and verify the exact public author artifact; never overwrite files."""
from pathlib import Path
import hashlib, urllib.request, zipfile
root=Path(__file__).resolve().parents[1]
folder=root/'vendor';folder.mkdir(exist_ok=True)
p=folder/'ceg4n-experiments.zip'
if not p.exists():
 tmp=p.with_suffix('.download')
 urllib.request.urlretrieve('https://zenodo.org/records/7126601/files/ceg4n-experiments.zip?download=1',tmp)
 tmp.replace(p)
b=p.read_bytes()
assert len(b)==42347035, 'Unexpected archive size'
assert hashlib.sha256(b).hexdigest()=='5ae00031f93139285578c9f227fa637036068ac161a3aa5007933baba2749306','Invalid SHA256'
assert hashlib.md5(b).hexdigest()=='a42c21586a78bf1ae437312b3ca05d5e','Invalid MD5'
target=folder/'ceg4n-experiments'
if target.exists(): print('Artifact already exists; no file overwritten.')
else:
 with zipfile.ZipFile(p) as z:
  for i in z.infolist(): assert (folder/i.filename).resolve().is_relative_to(folder.resolve())
  z.extractall(folder)
 print('Verified artifact extracted.')
