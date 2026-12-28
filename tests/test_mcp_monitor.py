import asyncio
import json
import sys
from pathlib import Path

from typer.testing import CliRunner
from openvals.cli.app import app
from openvals.diagnostics.mcp_monitor import discover, probe

DEMO = Path(__file__).resolve().parents[1] / "examples/mcp_demo.py"


def test_discovery(tmp_path):
    for file, key in [(".mcp.json","mcpServers"),(".cursor/mcp.json","mcpServers"),(".vscode/mcp.json","servers")]:
        path = tmp_path/file
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps({key:{"demo":{"command":"SECRET","disabled":True}}}))
    report = discover(tmp_path)
    assert len(report["servers"]) == 3 and "SECRET" not in str(report)
    assert all(s["state"] == "disabled" for s in report["servers"])
    (tmp_path/".mcp.json").write_text("{")
    assert len(discover(tmp_path)["servers"]) == 2


def test_cli(tmp_path):
    out = tmp_path/"report.json"
    args = ["mcp", "--stdio", json.dumps([sys.executable,str(DEMO)]), "-o",str(out)]
    runner = CliRunner()
    result = runner.invoke(app,args)
    assert result.exit_code == 0, result.output
    report = json.loads(out.read_text())
    assert report["health"] == "responsive"
    assert report["tools"] == ["ticket_count","ticket_status"]
    assert runner.invoke(app,args).exit_code != 0


def test_timeout():
    assert asyncio.run(probe([sys.executable,"-c","import time;time.sleep(5)"],0.2))["error"] == "timeout"


def test_cycle(tmp_path):
    path = tmp_path/"cycle.py"
    path.write_text(DEMO.read_text().replace("if first:", "if True:"))
    r = asyncio.run(probe([sys.executable,str(path)]))
    assert r["health"] == "responsive" and r["tools"] is None and r["stage"] == "tools/list"


def test_no_tools(tmp_path):
    path = tmp_path/"simple.py"
    path.write_text(DEMO.read_text().replace('{"tools": {}}','{}'))
    assert asyncio.run(probe([sys.executable,str(path)]))["inventory"] == "unsupported"


def test_launch():
    assert asyncio.run(probe(["/missing/ov-test"]))["stage"] == "launch"
