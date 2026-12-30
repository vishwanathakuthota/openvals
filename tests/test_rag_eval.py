import json
import math
import pytest
from openvals.diagnostics import rag_eval as e


def test_partial_rank():
    result = e.scores(["x", "a"], ["a", "b"], 2)
    assert result["precision"] == result["recall"] == result["rr"] == 0.5
    assert result["ndcg"] == pytest.approx(1 / (math.log2(3) + 1))


def test_zero():
    assert set(e.scores(["a"], ["x"], 1).values()) == {0}


def test_control():
    assert all(v is None for v in e.scores(["x"], [], 1).values())


@pytest.mark.parametrize("ids,k", [(["a", "a"], 2), ([], 1), (["x"], 0)])
def test_invalid(ids, k):
    with pytest.raises(ValueError):
        e.scores(ids, ["a"], k)


def test_reports(tmp_path):
    votes = {m + "_" + x: True for x in e.CHECKS for m in e.MODELS[2:]}
    row = dict(
        question="Q",
        reference="ref",
        answer="<script>",
        retrieved=["travel"],
        retrieval_ms=1,
        generation_ms=2,
        **votes,
        **e.scores(["travel"], ["travel"], 1),
    )
    other = {
        **row,
        **e.scores(["travel"], [], 1),
        "answer": "UNKNOWN",
        "mistral_grounded": False,
    }
    s = e.export(tmp_path, [row, other], 1, {})
    assert (
        s["precision"] == 1 and s["disputed_cases"] == 1 and s["abstained_on_missing"]
    )
    assert "<script>" not in (tmp_path / "report.html").read_text()
    assert json.loads((tmp_path / "report.json").read_text())["summary"] == s
    assert len((tmp_path / "report.csv").read_text().splitlines()) == 3


def test_truncated(monkeypatch):
    monkeypatch.setattr(
        e,
        "call",
        lambda *a, **kw: dict(response="abc", done=True, done_reason="length"),
    )
    with pytest.raises(ValueError):
        e.generate(None, "llama3", "q", True)


def test_cpu_option():
    from typer.testing import CliRunner
    from openvals.cli.app import app

    result = CliRunner().invoke(app, ["rag-eval", "--top-k", "7"])
    assert result.exit_code == 2


def test_demo_path(tmp_path):
    import subprocess, sys
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "examples/rag_demo.py"
    if not __import__("importlib").util.find_spec("chromadb"):
        pytest.skip("Optional ChromaDB unavailable")
    (tmp_path / "openvals.rag.json").write_text("{}")
    result = subprocess.run(
        [sys.executable, str(path), str(tmp_path)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert str(tmp_path.resolve()) in result.stdout
    assert (tmp_path / "openvals.rag.json").read_text() == "{}"
    assert len(list(tmp_path.glob("run-*/openvals.rag.json"))) == 1
