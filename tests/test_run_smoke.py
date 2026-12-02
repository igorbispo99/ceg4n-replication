"""The wrapper must report an external timeout as 124 and keep the real return code."""
import json, os, shutil, subprocess, sys
from conftest import ROOT


def test_external_timeout_is_reported_as_124():
    label = f'pytest-timeout-{os.getpid()}'
    out = ROOT/'runs'/label
    try:
        proc = subprocess.run([sys.executable, str(ROOT/'scripts/run_smoke.py'), '--verifier', 'ESBMC',
                               '--benchmark', 'iris_4x2', '--objective', 'weighted', '--label', label, '--timeout', '1'],
                              capture_output=True, text=True, timeout=120)
        result = json.loads((out/'result.json').read_text())
        assert proc.returncode == 124
        assert result['status'] == 'interrompida_por_limite_de_tempo'
        assert result['exit_code'] == 124 and result['process_return_code'] != 0
        assert result['benchmark'] == 'iris_4x2' and result['objective'] == 'weighted' and result['properties'] == 3
    finally:
        shutil.rmtree(out, ignore_errors=True)
