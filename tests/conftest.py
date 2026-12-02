"""Make the upstream package and the project scripts importable.
Upstream resolves data/ relative to the working directory, so tests run from its ceg4n/ folder."""
import csv, json, os, pathlib, sys
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
UPSTREAM = ROOT/'vendor/ceg4n-experiments'
FIXTURES = ROOT/'tests/fixtures'
EVIDENCE = ROOT/'evidence/table1'
os.chdir(UPSTREAM/'ceg4n')
sys.path[:0] = [str(ROOT/'scripts')] + [str(UPSTREAM/q) for q in ['ceg4n/src', 'libs/nnenum/src', 'libs/nnequiv/src']]

from falsify import original, properties, quantized, run_onnx  # network helpers shared with the scripts  # noqa: F401  (re-exported to the test modules)

# Table I of the paper, one row per run, labelled as run_table1.py names the run directories.
with (ROOT/'results/tabela1-artigo.csv').open() as f:
    PAPER = [dict(row, label=f"t1-{row['verifier'].lower()}-{row['model']}-r{row['r'].replace('.', '')}")
             for row in csv.DictReader(f)]


def history(label):
    """Upstream history files of a committed run, in iteration order."""
    files = (EVIDENCE/label).glob('upstream-output/history-*/*.json')
    return sorted((json.loads(f.read_text()) for f in files), key=lambda h: h['iteration'])


def stats(label):
    [found] = (EVIDENCE/label).glob('upstream-output/stats-*/*.json')
    return json.loads(found.read_text())


def pytest_addoption(parser):
    parser.addoption('--slow', action='store_true', help='also re-execute CEG4N and ESBMC (a few minutes)')


def pytest_configure(config):
    config.addinivalue_line('markers', 'slow: re-executes CEG4N or ESBMC; enabled with --slow')


def pytest_collection_modifyitems(config, items):
    if config.getoption('--slow'):
        return
    for item in items:
        if 'slow' in item.keywords:
            item.add_marker(pytest.mark.skip(reason='re-executes CEG4N or ESBMC; run with --slow'))
