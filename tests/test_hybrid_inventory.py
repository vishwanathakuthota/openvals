import json, pytest
from typer.testing import CliRunner
from openvals.cli.app import app
from openvals.diagnostics import inventory as inv
from openvals.diagnostics.reliability import audit, metrics
import runpy
from pathlib import Path
demo = runpy.run_path(str(Path(__file__).resolve().parents[1] / "examples" / "judge_audit.py"))["demo"]


def test_audit():
    reports, labels = demo()
    m = audit(reports, labels)["judges"]["demo"]["grounded"]
    assert (
        m["agreement"],
        m["false_accept_rate"],
        m["repeat_agreement"],
        m["kappa"],
    ) == (0.5, 1, 0.5, 0)
    assert metrics([(True, True)])["kappa"] is None
    assert metrics([(True, False)])["false_accept_rate"] is None
    assert metrics([(True, False), (False, True)])["kappa"] == -1
    assert (
        audit(reports[:1], labels)["judges"]["demo"]["faithful"]["repeat_agreement"]
        is None
    )


@pytest.mark.parametrize("change", ["label", "answer", "missing", "vote"])
def test_invalid(change):
    reports, labels = demo()
    if change == "label":
        next(iter(labels.values()))["faithful"] = 1
    if change == "answer":
        reports[1]["rows"][0]["answer"] = "changed"
    if change == "missing":
        labels.popitem()
    if change == "vote":
        reports[0]["rows"][0]["demo_relevant"] = None
    with pytest.raises(ValueError):
        audit(reports, labels)


def test_scan_run(tmp_path, monkeypatch):
    monkeypatch.setattr(
        inv, "ollama", lambda key: {"x": {"parameters": "7B", "size_bytes": 42}}
    )
    run = tmp_path / "rag-runs" / ("a" * 32)
    run.mkdir(parents=True)
    for root in [tmp_path, run]:
        (root / "openvals.rag.json").write_text('{"pipelines":[{"name":"support"}]}')
    (tmp_path / "dbt_project.yml").touch()
    report = inv.scan(tmp_path)
    kinds = {r["kind"] for r in report["observations"]}
    assert {"rag_pipeline", "rag_run", "database_pipeline"} <= kinds
    assert "local_ip" not in kinds
    assert any(r.get("parameters") == "7B" for r in report["observations"])


def test_cli(tmp_path):
    reports, labels = demo()
    args = ["judge-audit"]
    for i, data in enumerate(reports + [labels]):
        p = tmp_path / str(i)
        p.write_text(json.dumps(data))
        args.extend(["--labels" if i == 2 else "--report", str(p)])
    runner = CliRunner()
    assert json.loads(runner.invoke(app, args).output)["runs"] == 2
    assert runner.invoke(app, ["rag-eval", "--no-judge", "--judge", "x"]).exit_code != 0
