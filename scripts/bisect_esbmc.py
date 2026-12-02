#!/usr/bin/env python3
"""Delta 05: which ESBMC release first breaks the artifact's command, and which solver it picks by default.

One quick harness (iris_4x2, r=0.01, bits [3,3,3], property 1.01; ~8 s with Boolector) is run by every ESBMC
release installed under .tools/ with the artifact's flags as they are (no solver option, so each release
uses its default solver) and with --boolector added. Each call runs in a memory-capped systemd scope with a
short timeout: the point is the parse/solver behaviour, not the time. Writes results/delta05-bisseccao.csv.
"""
import csv, json, os, pathlib, re, signal, subprocess, time

root = pathlib.Path(__file__).resolve().parents[1]
TOOLS = root/'.tools'
HARNESS = root/'runs/d05-versoes/harness/iris_4x2-r001-b3_3_3'
OUT = root/'runs/d05-bisseccao'
VERSIONS = ['6.10', '7.0', '7.4', '7.11', '8.0', '8.3', '8.4', '8.5', '8.6']
BIN = {v: TOOLS/('bin/esbmc' if v == '8.5' else f'esbmc-{v}/bin/esbmc') for v in VERSIONS}
ARTIGO = '--quiet --force-malloc-success --no-bounds-check --no-div-by-zero-check --no-pointer-check --interval-analysis --fixedbv'
TIMEOUT = 300
from ceg4n_compat import memory_limit, timed_prefix
MEMORY = memory_limit(4)


def run(version, flags, tag):
    out = OUT/f'{version}-{tag}'
    if (out/'record.json').exists():
        return json.loads((out/'record.json').read_text())
    out.mkdir(parents=True, exist_ok=True)
    cmd = [str(BIN[version]), 'main_1_01.c'] + flags.split() + [f'-I{HARNESS}']
    start = time.monotonic()
    with open(out/'output.txt', 'w') as so:
        proc = subprocess.Popen(MEMORY + timed_prefix() + [str(out/'time.txt')] + cmd,
                                cwd=HARNESS, stdout=so, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            proc.wait(timeout=TIMEOUT)
            timed_out = False
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            timed_out = True
    text = (out/'output.txt').read_text(errors='replace')
    timing = (out/'time.txt').read_text().split() if (out/'time.txt').exists() else []
    # The cap kills the whole scope, /usr/bin/time included, so an empty timing file means the memory limit.
    killed = not timed_out and (len(timing) < 2 or proc.returncode in (-9, 137) or 'signal 9' in text)
    solver = re.findall(r'(?:Solving with solver|with solver) ([A-Za-z0-9]+[ 0-9.]*)', text)
    if timed_out:
        result = 'TO'
    elif 'irep2_cast_error' in text:
        result = 'ERRO (irep2_cast_error)'
    elif killed:
        result = 'MEM'
    elif 'VERIFICATION SUCCESSFUL' in text:
        result = 'SUCESSO'
    elif 'VERIFICATION FAILED' in text:
        result = 'FALHA'
    else:
        result = f'ERRO (código {proc.returncode})'
    t = timing[-2:] if len(timing) >= 2 and not timed_out else [None, None]
    version_line = next((l for l in text.splitlines() if l.startswith('ESBMC version')), '')
    rec = dict(versao=version, opcoes=tag, resultado=result, solver=solver[-1].strip() if solver else '',
               padrao=bool(re.search(r'No solver specified; defaulting to', text)),
               tempo_s=t[0] and round(float(t[0]), 2), mem_mib=t[1] and round(int(t[1]) / 1024), codigo=proc.returncode,
               parede_s=round(time.monotonic() - start, 1),
               versao_impressa=version_line.replace('ESBMC version ', ''), comando=' '.join(cmd))
    (out/'record.json').write_text(json.dumps(rec, indent=1))
    print(rec['versao'], tag, rec['resultado'], rec['solver'], rec['tempo_s'], flush=True)
    return rec


rows = []
for v in VERSIONS:
    rows.append(run(v, ARTIGO, 'artefato'))
    rows.append(run(v, ARTIGO + ' --boolector', 'artefato+boolector'))
with (root/'results/delta05-bisseccao.csv').open('w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print('results/delta05-bisseccao.csv', len(rows), 'linhas')
