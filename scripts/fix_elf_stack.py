#!/usr/bin/env python3
"""Remove executable-stack requirements only from ELF libraries in .venv.
Reinstall wheels to undo. No system setting or system library is modified.
"""
import hashlib, json, pathlib, struct
root=pathlib.Path(__file__).resolve().parents[1]
records=[]
for p in sorted((root/'.venv').rglob('*.so*')):
 if not p.is_file(): continue
 with p.open('rb') as f: header=f.read(64)
 if header[:6]!=b'\x7fELF\x02\x01': continue
 phoff=struct.unpack_from('<Q',header,32)[0]; phsize,phnum=struct.unpack_from('<HH',header,54)
 with p.open('rb') as f:
  f.seek(phoff); ph=f.read(phsize*phnum)
 for i in range(phnum):
  typ,flags=struct.unpack_from('<II',ph,i*phsize)
  if typ!=0x6474e551 or not flags & 1: continue
  b=bytearray(p.read_bytes()); before=hashlib.sha256(b).hexdigest()
  struct.pack_into('<I',b,phoff+i*phsize+4,flags & ~1)
  tmp=p.with_suffix(p.suffix+'.patched'); tmp.write_bytes(b); tmp.chmod(p.stat().st_mode); tmp.replace(p)
  records.append({'file':str(p.relative_to(root)),'sha256_before':before,'sha256_after':hashlib.sha256(b).hexdigest(),'program_header':i,'flags_before':flags,'flags_after':flags & ~1})
# Kept inside the (git-ignored) venv; evidence/elf-adjustments.json records the original machine.
path=root/'.venv/elf-adjustments.json'
prior=json.loads(path.read_text()) if path.exists() else []
path.write_text(json.dumps(prior+records,indent=2)+'\n')
print(json.dumps(records,indent=2))
