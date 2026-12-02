"""Consistency of the committed Table I runs (evidence/table1/) and of the comparison built from them."""
import csv, json, shutil
import numpy as np
import pytest
import summarize_table1
from conftest import EVIDENCE, PAPER, ROOT, history, properties, quantized, run_onnx, stats
from ceg4n.ceg4n import ExperimentRunner
from ceg4n.nn import model_provider
from ceg4n.quantization.static import quantization_strategy

RUNS = [pytest.param(row, id=row['label']) for row in PAPER]


def test_summary_reproduces_the_committed_comparison(tmp_path, monkeypatch, capsys):
    # Fresh-clone view: no runs/, only the committed evidence.
    (tmp_path/'results').mkdir()
    shutil.copy(ROOT/'results/tabela1-artigo.csv', tmp_path/'results')
    (tmp_path/'evidence').symlink_to(ROOT/'evidence')
    monkeypatch.setattr(summarize_table1, 'root', tmp_path)
    monkeypatch.setattr('sys.argv', ['summarize_table1.py'])
    summarize_table1.main()
    rows = lambda path: list(csv.DictReader(path.open(newline='')))
    assert rows(tmp_path/'results/tabela1-reproducao.csv') == rows(ROOT/'results/tabela1-reproducao.csv')
    assert 'Concluídas: 18/18; status igual: 16; bits iguais: 12' in capsys.readouterr().out


@pytest.mark.parametrize('row', RUNS)
def test_run_used_the_delta_03_configuration(row):
    result = json.loads((EVIDENCE/row['label']/'result.json').read_text())
    assert (result['benchmark'], result['verifier'], result['size']) == (row['model'], row['verifier'], float(row['r']))
    assert (result['status'], result['exit_code']) == ('concluida', 0)
    assert (result['entry'], result['objective'], result['seed'], result['equivalence']) == ('api', 'weighted', 7777, 'TOP')
    assert result['properties'] == len(properties(row['model'], result['size'])) == 3
    if row['verifier'] == 'ESBMC':
        assert (result['esbmc_encoding'], result['esbmc_solver']) == ('fixedbv', 'boolector')


@pytest.mark.parametrize('row', RUNS)
def test_history_agrees_with_the_final_statistics(row):
    h, s = history(row['label']), stats(row['label'])
    # One file per iteration; upstream's counter is the index of the last one.
    assert [it['iteration'] for it in h] == list(range(len(h))) and s['iteration'] == len(h) - 1
    assert s['bits_sequences'] == [h[-1]['bits_sequence']]
    assert [it['failure'] for it in h] == [0] * (len(h) - 1) + [s['failure']]
    # Each iteration but the last stops at its first valid counterexample, and all of them reach the statistics.
    assert [len(it['valid_counter_examples']) for it in h] == [1] * (len(h) - 1) + [0]
    assert [ce['x'] for ce in s['counter_examples']] == [ce['x'] for it in h for ce in it['valid_counter_examples']]


@pytest.mark.parametrize('row', RUNS)
def test_exported_quantized_network_matches_the_last_verified_bits(row):
    # The verifiers read quantized/<model>.onnx, while the replay tests rebuild the network with PyTorch.
    # After a quantization failure (QF) the file still holds the bits of the previous iteration.
    bits = [it['bits_sequence'] for it in history(row['label']) if it['bits_sequence']][-1]
    props = properties(row['model'], float(row['r']))
    rng = np.random.default_rng(0)
    x = np.concatenate([np.asarray(p['x'], np.float32) for p in props] +
                       [rng.uniform(p['lower_bounds'][0], p['upper_bounds'][0], (50, 4)) for p in props]).astype(np.float32)
    exported = run_onnx(EVIDENCE/row['label']/'quantized'/(row['model'] + '.onnx'), x)
    np.testing.assert_allclose(exported, quantized(row['model'], bits, x), atol=1e-5)


@pytest.mark.parametrize('row', RUNS)
def test_reported_accuracies_are_reproducible(row):
    s = stats(row['label'])
    bits = s['bits_sequences'][-1]
    reported = (s['original_model_accuracy'], s['original_model_loss'], s['quantized_model_accuracy'], s['quantized_model_loss'])
    if not bits:  # upstream skips the statistics when no bits were found
        assert reported == (-1, -1, -1, -1)
        return
    collect = lambda model: ExperimentRunner._collect_stats(None, model.eval(), row['model'], is_acasxu=False)
    measured = collect(model_provider(row['model']).model) + collect(quantization_strategy.quantize(row['model'], bits).model)
    assert measured == pytest.approx(reported, rel=1e-6)
