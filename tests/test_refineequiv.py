"""The public CLI must preserve execution records and distinguish execution from proof."""

import importlib.util
import json
import shlex
from types import SimpleNamespace

import pytest

from conftest import ROOT

spec = importlib.util.spec_from_file_location("refineequiv", ROOT / "refineequiv.py")
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


def test_dry_run_selects_documented_configuration_without_setup(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    assert cli.main(["run", "--dry-run", "--label", "preview"]) == 0
    cmd = shlex.split(capsys.readouterr().out.splitlines()[-1])
    assert cmd[:2] == [str(tmp_path / ".venv/bin/python"), str(tmp_path / "scripts/run_smoke.py")]
    for flag, value in (("--entry", "api"), ("--objective", "weighted"), ("--search", "nsgaii"),
                        ("--benchmark", "iris_4x2"), ("--seed", "7777"),
                        ("--esbmc-encoding", "fixedbv"), ("--esbmc-solver", "boolector")):
        assert cmd[cmd.index(flag) + 1] == value
    assert not (tmp_path / "runs").exists()


@pytest.mark.parametrize("options", [
    ["--label", "../../evidence"], ["--label", "/tmp/output"], ["--label", ".."],
    ["--timeout", "0"], ["--witnesses", "-1"], ["--exclusion-radius", "nan"],
    ["--witnesses", "2", "--exclusion-radius", "inf"],
    ["--search-near"], ["--exclusion-radius", "0.001"],
    ["--verifier", "NNEQUIV", "--witnesses", "2"],
    ["--verifier", "NNEQUIV", "--pairwise"],
    ["--verifier", "NNEQUIV", "--esbmc-encoding", "floatbv"],
])
def test_invalid_requests_fail_before_creating_a_run(tmp_path, monkeypatch, options):
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    with pytest.raises(SystemExit) as exc:
        cli.main(["run", "--dry-run", *options])
    assert exc.value.code == 2
    assert not (tmp_path / "runs").exists()


def test_existing_run_is_preserved(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    directory = tmp_path / "runs/saved"
    directory.mkdir(parents=True)
    record = directory / "result.json"
    record.write_text('{"status": "keep me"}')
    with pytest.raises(SystemExit) as exc:
        cli.main(["run", "--label", "saved"])
    assert exc.value.code == 2
    assert record.read_text() == '{"status": "keep me"}'


def test_run_passes_extensions_and_exit_status_to_existing_harness(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "check_environment", lambda verifier: True)
    properties = tmp_path / "vendor/ceg4n-experiments/data/properties/iris_4x2.json"
    properties.parent.mkdir(parents=True)
    properties.write_text('[{"id": "1.01", "ball_size": 0.01}]')
    calls = []

    def execute(cmd, **kwargs):
        calls.append((cmd, kwargs))
        return SimpleNamespace(returncode=124)

    monkeypatch.setattr(cli.subprocess, "run", execute)
    assert cli.main(["run", "--search", "greedy", "--witnesses", "8", "--search-near", "--pairwise",
                     "--multi-property", "--property-id", "1.01", "--label", "extensions"]) == 124
    [(cmd, kwargs)] = calls
    assert kwargs["cwd"] == tmp_path
    assert cmd[cmd.index("--search") + 1] == "greedy"
    assert cmd[cmd.index("--witnesses") + 1] == "8"
    assert {"--search-near", "--pairwise", "--multi-property"} <= set(cmd)


def test_mismatched_property_is_rejected_before_harness_execution(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "check_environment", lambda verifier: True)
    properties = tmp_path / "vendor/ceg4n-experiments/data/properties/iris_4x2.json"
    properties.parent.mkdir(parents=True)
    properties.write_text('[{"id": "1.03", "ball_size": 0.03}]')
    with pytest.raises(SystemExit) as exc:
        cli.main(["run", "--property-id", "1.03"])
    assert exc.value.code == 2
    assert not (tmp_path / "runs").exists()


def test_missing_setup_reports_remedies(tmp_path, capsys):
    assert not cli.check_environment("ESBMC", root=tmp_path)
    output = capsys.readouterr().out
    assert "bash scripts/bootstrap.sh" in output
    assert "bash scripts/install_tools.sh" in output
    assert "bash scripts/build_onnx2c.sh" in output
    assert not cli.check_environment("NNEQUIV", root=tmp_path)
    assert "onnx2c" not in capsys.readouterr().out


@pytest.mark.parametrize("exit_code,bits,failure", [(0, [3, 3, 3], 0), (0, [], 0), (0, [3, 3, 3], 1), (124, None, None)])
def test_inspect_reports_records_without_certifying_equivalence(tmp_path, capsys, exit_code, bits, failure):
    record = tmp_path / "result.json"
    record.write_text(json.dumps({"exit_code": exit_code}))
    if bits is not None:
        stats = tmp_path / "upstream-output/stats-example/final.json"
        stats.parent.mkdir(parents=True)
        stats.write_text(json.dumps({"benchmark": "iris_4x2", "failure": failure,
                                     "bits_sequences": [bits], "iteration": 0}))
    before = {p: p.read_bytes() for p in tmp_path.rglob("*.json")}
    assert cli.main(["inspect", str(tmp_path)]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["execution"]["exit_code"] == exit_code
    assert "not an equivalence proof" in output["interpretation"]
    if bits is not None:
        assert output["statistics"][0]["bits_sequences"] == [bits]
        assert output["statistics"][0]["failure"] == failure
    else:
        assert output["statistics"] == []
    assert {p: p.read_bytes() for p in before} == before
