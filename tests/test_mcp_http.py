import asyncio
import json
import httpx
import pytest
from openvals.diagnostics.mcp_http import monitor
from openvals.cli.app import app
from typer.testing import CliRunner


@pytest.mark.parametrize("status", [200, 401, 403, 302])
def test_http(monkeypatch, status):
    monkeypatch.setenv("TEST_ACCESS", "secret-test")
    calls = []

    def handler(req):
        assert req.headers["authorization"] == "Bearer secret-test"
        if req.method == "DELETE":
            calls.append("cleanup")
            return httpx.Response(204)
        msg = json.loads(req.content)
        method = msg["method"]
        calls.append(method)
        headers = {}
        if method == "initialize":
            headers["Mcp-Session-Id"] = "private-session"
            result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}}
        else:
            assert req.headers["Mcp-Session-Id"] == "private-session"
            assert req.headers["MCP-Protocol-Version"] == "2025-06-18"
            if method == "notifications/initialized":
                return httpx.Response(202)
            if method == "ping":
                return httpx.Response(
                    200,
                    headers={"Content-Type": "text/event-stream"},
                    text='data: {"jsonrpc":"2.0","id":2,"result":{}}\n\n',
                )
            assert method == "tools/list"
            if status != 200:
                return httpx.Response(
                    status,
                    headers={
                        "Location": "https://example.org",
                        "WWW-Authenticate": 'Bearer error="insufficient_scope"',
                    },
                    text="secret-test",
                )
            result = {"tools": [{"name": "status"}]}
        return httpx.Response(
            200,
            json={"id": msg["id"], "jsonrpc": "2.0", "result": result},
            headers=headers,
        )

    r = asyncio.run(
        monitor(
            "https://example.org/mcp",
            "TEST_ACCESS",
            transport=httpx.MockTransport(handler),
        )
    )
    assert r["health"] == "responsive" and calls[-1] == "cleanup"
    assert "secret-test" not in str(r) and "private-session" not in str(r)
    assert r["tools"] == (["status"] if status == 200 else None)
    assert r["access"]["tools/list"]["status"] == status
    assert r["execution_permission"] == "untested"
    assert len(calls) == 5


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com",
        "https://user@example.com",
        "https://example.com/?token=x",
        "http://127.0.0.1",
    ],
)
def test_reject(url):
    assert asyncio.run(monitor(url, "NO_KEY"))["stage"] == "configuration"


def test_flags():
    assert CliRunner().invoke(app, ["mcp", "--token-env", "KEY"]).exit_code == 2
    assert (
        CliRunner()
        .invoke(app, ["mcp", "--http", "https://example.com", "--stdio", "[]"])
        .exit_code
        == 2
    )
