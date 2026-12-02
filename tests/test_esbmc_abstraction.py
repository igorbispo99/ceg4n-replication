"""The C programs ESBMC verified in Table I (onnx2c networks plus the CEG4N harness), checked against
the networks and properties they stand for, and the upstream ESBMC command run on them."""
import os, re, shutil, subprocess
import numpy as np
import pytest
from conftest import EVIDENCE, PAPER, ROOT, history, original, properties, quantized
from ceg4n.constants import CMD_TEMPLATE
from ceg4n_compat import macos_esbmc_template, patch_esbmc_template

ESBMC_RUNS = [pytest.param(row, id=row['label']) for row in PAPER if row['verifier'] == 'ESBMC']
ESBMC = shutil.which('esbmc', path=os.pathsep.join([str(ROOT/'.tools/bin'), os.environ['PATH']]))
needs_esbmc = pytest.mark.skipif(ESBMC is None, reason='ESBMC not installed (scripts/install_tools.sh)')

# Calls both generated networks on inputs read from stdin.
DRIVER = r'''
#include <stdio.h>
#include "original.h"
#include "quantized.h"
int main(void) {
  float x[1][4], o[1][3], q[1][3];
  while (scanf("%f %f %f %f", &x[0][0], &x[0][1], &x[0][2], &x[0][3]) == 4) {
    original(x, o); quantized(x, q);
    printf("%.9g %.9g %.9g %.9g %.9g %.9g\n", o[0][0], o[0][1], o[0][2], q[0][0], q[0][1], q[0][2]);
  }
}
'''


def abstraction(row):
    return EVIDENCE/row['label']/'abstractions/esbmc'/row['model']


def esbmc(template, harness):
    # Same substitutions as upstream's ESBMCChecker, which also runs the command through a shell.
    cmd = template.replace('@benchmark', str(harness)).replace('@esbmc', ESBMC).replace('@HEADERS', f'-I{harness.parent}')
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=600)


@pytest.mark.skipif(shutil.which('gcc') is None, reason='gcc not installed')
@pytest.mark.parametrize('row', ESBMC_RUNS)
def test_c_networks_compute_the_onnx_networks(row, tmp_path):
    bits = [it['bits_sequence'] for it in history(row['label']) if it['bits_sequence']][-1]
    props = properties(row['model'], float(row['r']))
    rng = np.random.default_rng(0)
    x = np.concatenate([np.asarray(p['x'], np.float32) for p in props] +
                       [rng.uniform(p['lower_bounds'][0], p['upper_bounds'][0], (200, 4)) for p in props]).astype(np.float32)
    (tmp_path/'driver.c').write_text(DRIVER)
    subprocess.run(['gcc', '-std=c99', '-I', str(abstraction(row)), '-o', str(tmp_path/'driver'), str(tmp_path/'driver.c'), '-lm'], check=True)
    out = subprocess.run([str(tmp_path/'driver')], input='\n'.join(' '.join(f'{v:.9g}' for v in r) for r in x),
                         capture_output=True, text=True, check=True).stdout
    c = np.loadtxt(out.splitlines(), dtype=np.float32)
    np.testing.assert_allclose(c[:, :3], original(row['model'], x), atol=1e-5)
    np.testing.assert_allclose(c[:, 3:], quantized(row['model'], bits, x), atol=1e-5)


@pytest.mark.parametrize('row', ESBMC_RUNS)
def test_harness_assumes_exactly_the_property_box(row):
    harnesses = sorted(abstraction(row).glob('main_*.c'))
    assert harnesses
    for harness in harnesses:
        prop_id = '.'.join(re.fullmatch(r'main_(\d+)_(\d+)\.c', harness.name).groups())
        [prop] = [p for p in properties(row['model'], float(row['r'])) if p['id'] == prop_id]
        src = harness.read_text()
        for name in ('lower_bounds', 'upper_bounds'):
            values = re.search(name + r'\[BATCH\]\[WIDTH\] = \s*\{\{([^}]*)\}\}', src).group(1).split(',')
            np.testing.assert_array_equal(np.float32(values), np.float32(prop[name][0]), err_msg=f'{harness.name} {name}')
        assert re.search(r'#define EQUIVALENCE 0\b', src), 'top-1 equivalence expected'


@needs_esbmc
def test_upstream_command_aborts_on_esbmc_8_5_0():
    # Why ceg4n_compat drops one of '--interval-analysis --fixedbv': together they crash ESBMC 8.5.0.
    proc = esbmc(macos_esbmc_template(CMD_TEMPLATE), EVIDENCE/'t1-esbmc-iris_4x2-r001/abstractions/esbmc/iris_4x2/main_1_01.c')
    assert proc.returncode != 0
    assert 'irep2_cast_error' in proc.stdout + proc.stderr


@pytest.mark.slow
@needs_esbmc
@pytest.mark.parametrize('label,harness', [
    ('t1-esbmc-iris_4x2-r001', 'main_1_01.c'), ('t1-esbmc-iris_4x2-r003', 'main_2_03.c')])
def test_patched_command_reproduces_the_committed_verdict(label, harness):
    harness = next((EVIDENCE/label).glob(f'abstractions/esbmc/*/{harness}'))
    verdict = lambda text: [line for line in text.splitlines() if line.startswith('VERIFICATION ')]
    proc = esbmc(macos_esbmc_template(patch_esbmc_template(CMD_TEMPLATE, 'fixedbv', 'boolector')), harness)
    assert verdict(proc.stdout) == verdict((harness.parent/(harness.name + '-output.txt')).read_text())
