import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from openvals.cli.app import app
from openvals.diagnostics import rag_eval as e
from openvals.diagnostics.rag_inputs import load_inputs, ready

ROOT = Path(__file__).resolve().parents[1] / "examples" / "rag_custom"


def test_input():
    docs, cases = load_inputs(ROOT / "docs", ROOT / "questions.json")
    assert len(docs) == 2 and cases[0][1] == []


@pytest.mark.parametrize(
    "ids,reference",
    [(["missing"], "x"), ([], "x"), (["a"], "UNKNOWN"), (["a", "a"], "x"), ("a", "x")],
)
def test_bad(tmp_path, ids, reference):
    (tmp_path / "a.txt").write_text("a")
    path = tmp_path / "cases.json"
    path.write_text(json.dumps([dict(question="q", expected=ids, reference=reference)]))
    with pytest.raises(ValueError):
        load_inputs(tmp_path, path)


def test_check(monkeypatch, tmp_path):
    monkeypatch.setattr(e, "ready", lambda *a: {})
    result = CliRunner().invoke(
        app,
        [
            "rag-eval",
            "--check",
            "--json",
            "--judge",
            "custom",
            "--output",
            str(tmp_path / "no"),
        ],
    )
    assert result.exit_code == 0, result.output
    assert "custom" in json.loads(result.stdout)["models"]
    assert not (tmp_path / "no").exists()


def test_duplicate():
    with pytest.raises(ValueError):
        ready(["embed", "model", "judge", "judge:latest"], e.DOCS, e.CASES, 1, False)


def test_refusal(tmp_path):
    rows = []
    for answer, ids in [("UNKNOWN.", []), ("42", []), ("unknown", ["travel"])]:
        rows.append(
            dict(
                question="q",
                reference="r",
                answer=answer,
                retrieved=["travel"],
                retrieval_ms=1,
                generation_ms=2,
                **e.scores(["travel"], ids, 1),
                **{"custom_" + k: False for k in e.CHECKS},
            )
        )
    summary = e.export(tmp_path, rows, 1, {}, models=["embed", "model", "custom"])
    assert (
        summary["correct_refusal"]
        == summary["missed_refusal"]
        == summary["false_refusal"]
        == 1
    )
    assert summary["control_conflicts"] == 1 and summary["disputed_cases"] is None
    assert rows[0]["judge_conflicts"] == ["custom"]
