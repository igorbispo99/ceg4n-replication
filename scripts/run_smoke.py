#!/usr/bin/env python3
"""Capture a real execution; distinguish exit failure from an external timeout."""
import argparse, datetime, json, os, pathlib, shutil, subprocess, sys, time, threading
import psutil

root = pathlib.Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--verifier', choices=['ESBMC', 'NNEQUIV'], default='ESBMC')
p.add_argument('--timeout', type=int, default=180)
p.add_argument('--label', default=None)
p.add_argument('--live', action='store_true', help='Stream real child output to this terminal while saving the full log')
p.add_argument('--property-id', default=None)
p.add_argument('--entry', choices=['cli','api'], default='api')
p.add_argument('--benchmark', default='iris_3x2')
p.add_argument('--esbmc-encoding', choices=['floatbv','fixedbv','fixedbv-ia'], default='floatbv')
p.add_argument('--esbmc-solver', default=None, help='ESBMC 8.5.0 defaults to bitwuzla')
p.add_argument('--size', type=float, default=0.01)
p.add_argument('--objective', choices=['single','weighted','multi'], default='single', help="API only; 'weighted' is the paper's per-layer weighted sum (1000 generations)")
p.add_argument('--search', choices=['nsgaii','greedy'], default='nsgaii', help="API only; 'greedy' is the delta 04 alternative to NSGA-II")
p.add_argument('--seed', type=int, default=7777, help='API only')
p.add_argument('--esbmc-version', choices=['8.5','6.10','7.0','8.6','8.7'], default='8.5', help='API only (delta 05); 8.5 is .tools/bin/esbmc')
p.add_argument('--multi-property', action='store_true', help='API only (delta 05)')
p.add_argument('--pairwise', action='store_true', help='API only (delta 05)')
p.add_argument('--witnesses', type=int, default=0, help='API only (delta 06): ESBMC calls per property, excluding spurious witnesses')
p.add_argument('--exclusion-radius', type=float, default=2.0**-10, help='API only (delta 06)')
p.add_argument('--search-near', action='store_true', help='API only (delta 06): search each excluded neighborhood in float32')
a = p.parse_args()
label = a.label or 'smoke-' + a.verifier.lower()
out = root/'runs'/label
out.mkdir(parents=True, exist_ok=False)
upstream = root/'vendor/ceg4n-experiments'
env = os.environ.copy()
env['PATH']=str(root/'.tools/bin')+os.pathsep+env['PATH']; env.update(CEG4N_RUN_DIR=str(out), PYTHONPATH=os.pathsep.join(str(upstream/q) for q in ['ceg4n/src','libs/nnenum/src','libs/nnequiv/src']), PYTHONUNBUFFERED='1', PYTHONHASHSEED='7777', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1', CUDA_VISIBLE_DEVICES='')
cmd = [str(root/'.venv/bin/python'), '-u', str(root/('scripts/launch_ceg4n.py' if a.entry=='cli' else 'scripts/launch_ceg4n_api.py')), '--benchmark',a.benchmark,'--optimizer','NSGAII','--verifier',a.verifier,'--equivalence','TOP','--size',str(a.size)]
if a.entry=='api':
 cmd += ['--objective', a.objective, '--esbmc-encoding', a.esbmc_encoding, '--search', a.search, '--seed', str(a.seed)] + (['--esbmc-solver', a.esbmc_solver] if a.esbmc_solver else [])
 if a.esbmc_version!='8.5': cmd += ['--esbmc-bin', str(root/f'.tools/esbmc-{a.esbmc_version}/bin/esbmc')]
 cmd += ['--multi-property']*a.multi_property + ['--pairwise']*a.pairwise
 if a.witnesses: cmd += ['--witnesses', str(a.witnesses), '--exclusion-radius', repr(a.exclusion_radius)] + ['--search-near']*a.search_near
else: assert a.objective=='single' and a.benchmark=='iris_3x2' and a.size==0.01 and a.search=='nsgaii' and a.seed==7777, 'The CLI path keeps the delta 01 configuration'
n_props = sum(1 for q in json.loads((upstream/'data/properties'/(a.benchmark+'.json')).read_text()) if q['ball_size']==a.size)
if a.property_id:
 assert a.entry=='api', 'Property filtering is available only with the API harness'
 cmd += ['--property-id', a.property_id]
meta = {'command':cmd,'cwd':str(upstream/'ceg4n'),'entry':a.entry,'objective':('gpfq' if a.entry=='cli' else a.objective),'search':a.search,'seed':a.seed,'benchmark':a.benchmark,'verifier':a.verifier,'equivalence':'TOP','size':a.size,'property_id':a.property_id,'esbmc_encoding':a.esbmc_encoding,'esbmc_solver':a.esbmc_solver or 'bitwuzla (padrão)','esbmc_version':a.esbmc_version,'multi_property':a.multi_property,'pairwise':a.pairwise,'witnesses':a.witnesses,'exclusion_radius':(a.exclusion_radius if a.witnesses else None),'search_near':a.search_near,'properties':(1 if a.property_id else n_props),'external_timeout_seconds':a.timeout,'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
start = time.monotonic()
with (out/'terminal.log').open('w') as f:
 if not a.live: print('$ '+' '.join(cmd), flush=True)
 f.write('$ '+' '.join(cmd)+'\n'); f.flush()
 proc = subprocess.Popen(cmd, cwd=meta['cwd'], env=env, stdout=(subprocess.PIPE if a.live else f), stderr=subprocess.STDOUT, start_new_session=True)
 def relay():
  for line in iter(proc.stdout.readline, b''):
   value=line.decode('utf-8',errors='replace')
   f.write(value); f.flush()
   print(value,end='',flush=True)
 if a.live:
  relay_thread=threading.Thread(target=relay,daemon=True)
  relay_thread.start()
 try:
  code=proc.wait(timeout=a.timeout)
  status='concluida' if code==0 else 'falha'
 except subprocess.TimeoutExpired:
  status='interrompida_por_limite_de_tempo'
  children=psutil.Process(proc.pid).children(recursive=True)
  for child in reversed(children):
   try: child.kill()
   except psutil.NoSuchProcess: pass
  proc.kill(); proc.wait(); code=124
 if a.live: relay_thread.join(timeout=5)
 meta.update(status=status,exit_code=code,process_return_code=proc.returncode,duration_seconds=round(time.monotonic()-start,3),ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
 f.write('\nRESULTADO '+json.dumps(meta,ensure_ascii=False)+'\n')
(out/'result.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False)+'\n')
# Preserve small generated evidence, including C/ONNX models and upstream statistics.
for source,name in ([] if a.entry=='api' else [(upstream/'output','upstream-output'),(pathlib.Path('/tmp/abstractions/esbmc/iris_3x2'),'abstractions'),(pathlib.Path('/tmp/original/iris_3x2.onnx'),'original.onnx'),(pathlib.Path('/tmp/quantized/iris_3x2.onnx'),'quantized.onnx')]):
 if source.is_dir(): shutil.copytree(source,out/name,dirs_exist_ok=True)
 elif source.is_file(): shutil.copy2(source,out/name)
if not a.live: print((out/'terminal.log').read_text(),end='')
else:
 print(f'\nSTATUS: {status} | EXIT: {code} | DURACAO: {meta["duration_seconds"]:.3f} s')
print('Registro:', (out/'result.json').relative_to(root))
sys.exit(code)
