import json
import pytest
from typer.testing import CliRunner
from openvals.cli.app import app
from openvals.diagnostics import inventory as inv


@pytest.mark.parametrize("age,tasks,state", [
    (0, 0, "idle"), (120, 2, "busy"), (121, 0, "configured"),
    (-1, 2, "configured"), (1, None, "running"), (1, False, "running")])
def test_activity(age, tasks, state):
    assert inv.activity({"heartbeat_unix": 500-age, "active_tasks": tasks}, 500) == state


def test_scan(tmp_path, monkeypatch):
    monkeypatch.setattr(inv, "ollama", lambda key: {"a", "b"} if key == "tags" else {"b"})
    (tmp_path / ".mcp.json").write_text('{"mcpServers":{"search":{"env":{"KEY":"SECRET"}}}}')
    (tmp_path / "openvals.inventory.json").write_text('{"assets":[{"kind":"rag","name":"HR"}]}')
    (tmp_path / "model.gguf").touch()
    out = tmp_path / "snapshot.json"
    args = ["scan", "--project", str(tmp_path), "-o", str(out)]
    runner = CliRunner()
    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.exception
    assert "SECRET" not in out.read_text() + result.output
    rows = json.loads(out.read_text())["observations"]
    assert {(r["name"], r["state"]) for r in rows} >= {
        ("a", "installed"), ("b", "loaded"), ("search", "configured"),
        ("HR", "configured"), ("model.gguf", "present")}
    assert runner.invoke(app, args).exit_code != 0


def test_partial(tmp_path, monkeypatch):
    def offline(key):
        raise ConnectionRefusedError
    monkeypatch.setattr(inv, "ollama", offline)
    (tmp_path / ".mcp.json").write_text("{")
    report = inv.scan(tmp_path)
    for key in (".mcp.json", "Ollama tags", "Ollama ps"):
        assert report["checks"][key] == "unavailable or invalid"
