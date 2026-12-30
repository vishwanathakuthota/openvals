"""Passive project inventory and explicit, local MCP stdio probes."""
import asyncio
import json
import re
import time
from pathlib import Path
from typing import Optional

import typer

from .inventory import decode, label

FILES = {".mcp.json": "mcpServers", ".cursor/mcp.json": "mcpServers",
         ".vscode/mcp.json": "servers"}
VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")


def discover(project):
    root = Path(project)
    rows, checks = [], {}
    for filename, key in FILES.items():
        path = root / filename
        try:
            if path.is_symlink() or path.parent.is_symlink():
                raise ValueError
            if not path.is_file():
                checks[filename] = "missing"
                continue
            with path.open("rb") as f:
                mapping = decode(f)[key]
            if not isinstance(mapping, dict):
                raise ValueError
            checks[filename] = "ok"
            for name, spec in mapping.items():
                if not isinstance(spec, dict):
                    checks[filename] = "partial"
                    continue
                try:
                    name = label(name)
                except ValueError:
                    checks[filename] = "partial"
                    continue
                transport = "url" if "url" in spec else "stdio" if "command" in spec else "unknown"
                rows.append(dict(name=name, source=filename, transport=transport,
                                 state="disabled" if spec.get("disabled") is True else "configured"))
        except (ValueError, KeyError, OSError, RecursionError):
            checks[filename] = "unreadable or invalid"
    return dict(servers=rows, checks=checks)


async def exchange(proc, report):
    async def send(obj):
        proc.stdin.write((json.dumps(dict(jsonrpc="2.0", **obj)) + "\n").encode())
        await proc.stdin.drain()

    async def request(number, method, params=None):
        msg = dict(id=number, method=method)
        if params is not None:
            msg["params"] = params
        await send(msg)
        while True:
            raw = await proc.stdout.readline()
            if not raw:
                raise EOFError
            response = json.loads(raw)
            if not isinstance(response, dict) or response.get("jsonrpc") != "2.0":
                raise ValueError
            if "method" in response:
                if "id" in response:
                    reply = {"result": {}} if response["method"] == "ping" else {
                        "error": {"code": -32601, "message": "Unsupported"}}
                    await send(dict(id=response["id"], **reply))
                continue
            if (type(response.get("id")) is not int or response["id"] != number
                    or "error" in response or not isinstance(response.get("result"), dict)):
                raise ValueError
            return response["result"]

    await lifecycle(request, send, report)


async def lifecycle(request, send, report):
    report["stage"] = "initialize"
    hello = await request(1, "initialize", dict(protocolVersion=VERSIONS[0],
                          capabilities={}, clientInfo=dict(name="OpenVals", version="0.6.4")))
    caps = hello.get("capabilities")
    if hello.get("protocolVersion") not in VERSIONS or not isinstance(caps, dict):
        raise ValueError
    report["protocol"] = hello["protocolVersion"]
    report["capabilities"] = [k for k in ("tools", "resources", "prompts", "logging") if k in caps]
    await send(dict(method="notifications/initialized"))
    report["stage"] = "ping"
    start = time.monotonic()
    await request(2, "ping")
    report.update(ping_ms=round((time.monotonic()-start)*1000, 3), health="responsive")
    if "tools" not in caps:
        report.update(inventory="unsupported", stage="complete")
        return
    report["stage"] = "tools/list"
    seen, names, params = set(), set(), {}
    for page in range(20):
        result = await request(3+page, "tools/list", params)
        if not isinstance(result.get("tools"), list):
            raise ValueError
        for tool in result["tools"]:
            name = tool.get("name") if isinstance(tool, dict) else None
            if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", name):
                raise ValueError
            names.add(name)
        cursor = result.get("nextCursor")
        if cursor is None:
            report.update(tools=sorted(names), inventory="complete", stage="complete")
            return
        if not isinstance(cursor, str) or not cursor or cursor in seen:
            raise ValueError
        seen.add(cursor)
        params = {"cursor": cursor}
    raise ValueError


async def probe(argv, timeout=10):
    report = dict(timestamp=time.time(), health="unverified", inventory="unknown",
                  tools=None, stage="launch")
    proc = None
    try:
        proc = await asyncio.create_subprocess_exec(*argv, stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, limit=1048576)
        await asyncio.wait_for(exchange(proc, report), timeout)
    except asyncio.TimeoutError:
        report["error"] = "timeout"
    except (ValueError, EOFError, OSError, RecursionError) as exc:
        report["error"] = type(exc).__name__
    finally:
        if proc:
            proc.stdin.close()
            if proc.returncode is None:
                try:
                    proc.terminate()
                except ProcessLookupError:
                    pass
            try:
                await asyncio.wait_for(proc.communicate(), 1)
            except asyncio.TimeoutError:
                if proc.returncode is None:
                    proc.kill()
                await proc.wait()
    return report


def mcp_command(project: Path = typer.Option(Path("."), exists=True, file_okay=False),
                http: Optional[str] = typer.Option(None, help="Explicit authorized MCP URL"),
                token_env: Optional[str] = typer.Option(None, help="Environment variable containing a bearer token"),
                stdio: Optional[str] = typer.Option(None, help="Trusted local command as a JSON array"),
                timeout: int = typer.Option(10, min=1, max=120),
                watch: int = typer.Option(0, min=0),
                output: Optional[Path] = typer.Option(None, "--output", "-o")):
    """List project declarations or check an explicit stdio or HTTP server."""
    if http is not None and stdio is not None or token_env is not None and not http:
        raise typer.BadParameter("Choose one transport. --token-env requires --http.")
    argv = None
    if stdio is not None:
        try:
            argv = json.loads(stdio)
            if not isinstance(argv, list) or not argv or not all(isinstance(x, str) for x in argv):
                raise ValueError
        except ValueError:
            raise typer.BadParameter("Use a JSON array of executable and arguments")
    if output and watch:
        raise typer.BadParameter("Use --output for a single snapshot only")
    while True:
        if http is not None:
            from .mcp_http import monitor
            result = asyncio.run(monitor(http, token_env, timeout))
        else:
            result = asyncio.run(probe(argv, timeout)) if argv else discover(project)
        data = json.dumps(result, indent=2)
        typer.echo(data)
        if output:
            try:
                with output.open("x", encoding="utf8") as f:
                    f.write(data + "\n")
            except OSError as exc:
                raise typer.BadParameter(str(exc)) from exc
        if not watch:
            if "error" in result:
                raise typer.Exit(1)
            return
        time.sleep(watch)
