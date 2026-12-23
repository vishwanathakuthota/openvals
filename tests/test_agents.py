import json
import time
import pytest
from typer.testing import CliRunner
from openvals.cli.app import app
from openvals.diagnostics.agents import AgentMonitor, workers


def test_sessions(tmp_path):
    def read():
        return workers(tmp_path)[0][0]
    with AgentMonitor("support", tmp_path, 1) as worker:
        assert read()["state"] == "idle"
        with worker.task():
            assert read()["state"] == "busy"
            with worker.task():
                assert read()["active"] == 2
        with pytest.raises(ValueError), worker.task():
            raise ValueError("secret")
        assert read()["failed"] == 1 and read()["completed"] == 2
        assert "secret" not in worker.path.read_text()
        before = json.loads(worker.path.read_text())["heartbeat"]
        time.sleep(1.3)
        assert json.loads(worker.path.read_text())["heartbeat"] > before
        assert workers(tmp_path, time.time()+125)[0][0]["state"] == "stale"
    assert read()["state"] == "stopped"


def test_cli(tmp_path):
    with AgentMonitor("a", tmp_path) as a, AgentMonitor("a", tmp_path):
        a.path.with_name("broken.json").write_text("{")
        assert len(workers(tmp_path)[0]) == 2
        for command in ("agents", "scan"):
            r = CliRunner().invoke(app, [command, "--project", str(tmp_path)])
            assert r.exit_code == 0, r.exception
            assert "idle" in r.output and "1 invalid" in r.output


def test_name():
    with pytest.raises(ValueError):
        AgentMonitor("../test")
