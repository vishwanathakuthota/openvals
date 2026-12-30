import json
import pytest
from typer.testing import CliRunner
from openvals.cli.app import app
from openvals.diagnostics import rag


def write(root, rows):
    (root / "openvals.rag.json").write_text(json.dumps({"pipelines": rows}))


def test_evidence(tmp_path):
    (tmp_path / "chroma.sqlite3").touch()
    assert rag.discover(tmp_path)["pipelines"] == []
    (tmp_path / "openvals.inventory.json").write_text(
        json.dumps(
            {
                "assets": [
                    {"kind": "rag", "name": "faq"},
                    {"kind": "agent", "name": "ignore"},
                ]
            }
        )
    )
    row = rag.discover(tmp_path)["pipelines"][0]
    assert row["retrieval"]["status"] == "unverified"
    assert "embedding" in row["missing"]
    write(
        tmp_path, [dict(name="faq", embedding="local", store="chroma", token="SECRET")]
    )
    result = rag.discover(tmp_path)
    assert len(result["pipelines"]) == 1 and "SECRET" not in str(result)
    assert result["pipelines"][0]["links"] == [["embedding", "store"]]


@pytest.mark.parametrize(
    "bad",
    [
        dict(top_k=True),
        dict(top_k=0),
        dict(chunk_size=32, overlap=32),
        dict(store="https://secret.example"),
        dict(name="../x"),
    ],
)
def test_invalid(tmp_path, bad):
    write(tmp_path, [{"name": "bad", **bad}, {"name": "ok"}])
    result = rag.discover(tmp_path)
    assert result["checks"]["openvals.rag.json"] == "partial"
    assert [r["name"] for r in result["pipelines"]] == ["ok"]


@pytest.mark.parametrize(
    "ids,state,rank",
    [(["other", "private"], "hit", 2), ([], "miss", None), (None, "error", None)],
)
def test_health(tmp_path, ids, state, rank):
    r = rag.check_retrieval(tmp_path, "a", lambda: ids, "private")
    assert r["status"] == state and r["rank"] == rank
    assert "private" not in (tmp_path / ".openvals/rag/a.json").read_text()
    assert rag.latest(tmp_path, "a", r["checked"] + 121)["status"] == "stale"
    assert rag.latest(tmp_path, "a", r["checked"] - 1)["status"] == "invalid"


def test_exception(tmp_path):
    assert rag.check_retrieval(tmp_path, "a", lambda: 1 / 0, "x")["status"] == "error"


def test_cli(tmp_path):
    args = ["rag", "--project", str(tmp_path), "-o", str(tmp_path / "out.json")]
    runner = CliRunner()
    assert runner.invoke(app, args).exit_code == 0
    assert runner.invoke(app, args).exit_code != 0
    (tmp_path / "openvals.rag.json").write_text("{")
    assert runner.invoke(app, args[:3]).exit_code == 1
