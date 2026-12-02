"""Re-execute Table I runs and compare them with the committed evidence (opt-in: pytest --slow).
With seed 7777 and one thread, CEG4N is deterministic: each NNEquiv run takes seconds and the two quickest
ESBMC runs about a minute each, so these are the ones repeated here."""
import json, os, shutil, subprocess, sys
import pytest
from conftest import EVIDENCE, PAPER, ROOT, history, stats

QUICK = [pytest.param(row, id=row['label']) for row in PAPER
         if row['verifier'] == 'NNEQUIV' or row['label'] in ('t1-esbmc-iris_4x2-r001', 't1-esbmc-iris_4x2-r003')]
TOOLS = ROOT/'.tools/bin'
KEYS = ['iteration', 'bits_sequences', 'counter_examples', 'failure',
        'original_model_accuracy', 'original_model_loss', 'quantized_model_accuracy', 'quantized_model_loss']


@pytest.mark.slow
@pytest.mark.parametrize('row', QUICK)
def test_rerun_reproduces_the_committed_run(row):
    if row['verifier'] == 'ESBMC' and not ((TOOLS/'esbmc').exists() and (TOOLS/'onnx2c').exists()):
        pytest.skip('ESBMC or onnx2c missing in .tools/bin')
    committed = json.loads((EVIDENCE/row['label']/'result.json').read_text())
    label = f"pytest-{row['label']}-{os.getpid()}"  # outside the t1-* pattern read by the other tests
    out = ROOT/'runs'/label
    cmd = [sys.executable, str(ROOT/'scripts/run_smoke.py'), '--verifier', row['verifier'], '--benchmark', row['model'],
           '--size', row['r'], '--objective', 'weighted', '--label', label, '--timeout', '900']
    if row['verifier'] == 'ESBMC':
        cmd += ['--esbmc-encoding', committed['esbmc_encoding'], '--esbmc-solver', committed['esbmc_solver']]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=1000)
        assert proc.returncode == 0, proc.stdout[-3000:]
        [found] = out.glob('upstream-output/stats-*/*.json')
        new = json.loads(found.read_text())
        assert {k: new[k] for k in KEYS} == {k: stats(row['label'])[k] for k in KEYS}
        new_history = sorted((json.loads(f.read_text()) for f in out.glob('upstream-output/history-*/*.json')),
                             key=lambda h: h['iteration'])
        strip = lambda h: [{k: v for k, v in it.items() if not k.endswith('_date')} for it in h]
        assert strip(new_history) == strip(history(row['label']))
    finally:
        shutil.rmtree(out, ignore_errors=True)
