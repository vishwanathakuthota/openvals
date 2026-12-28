"""Explicit MCP Streamable HTTP checks. No tool invocation or redirects."""

import asyncio
import json
import os
import re
import time
from urllib.parse import urlsplit

import httpx

from .mcp_monitor import lifecycle, VERSIONS


async def frames(response):
    mime = response.headers.get("content-type", "").split(";")[0].strip().lower()
    if mime not in ("application/json", "text/event-stream"):
        raise ValueError

    async def bounded():
        size = 0
        async for chunk in response.aiter_bytes():
            size += len(chunk)
            if size > 1048576:
                raise ValueError
            yield chunk

    buf = b""
    data = []
    async for chunk in bounded():
        buf += chunk
        if mime == "text/event-stream":
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                line = line.rstrip(b"\r")
                if line.startswith(b"data:"):
                    data.append(line[5:].lstrip())
                elif not line and data:
                    yield json.loads(b"\n".join(data))
                    data.clear()
    if mime == "application/json":
        yield json.loads(buf)


async def monitor(url, token_env=None, timeout=10, *, transport=None):
    report = dict(
        timestamp=time.time(),
        stage="configuration",
        health="unverified",
        inventory="unknown",
        tools=None,
        access={},
        execution_permission="untested",
        credential="bearer" if token_env else "none",
    )
    headers = {
        "Accept": "application/json, text/event-stream",
        "Accept-Encoding": "identity",
    }
    token = ""

    async def send(msg):
        method = msg["method"]
        async with client.stream(
            "POST", url, headers=headers, json={"jsonrpc": "2.0", **msg}
        ) as response:
            code = response.status_code
            entry = {"status": code, "outcome": "unverified"}
            report["access"][method] = entry
            if code in (401, 403):
                entry["outcome"] = (
                    "authentication_required_or_rejected"
                    if code == 401
                    else "forbidden"
                )
                challenge = response.headers.get("www-authenticate", "").lower()
                entry["bearer_challenge"] = challenge.startswith("bearer")
                entry["insufficient_scope"] = 'error="insufficient_scope"' in challenge
                raise PermissionError
            if "id" not in msg:
                if code != 202:
                    raise ValueError
                entry["outcome"] = "accepted"
                return
            if code != 200:
                raise ValueError
            async for obj in frames(response):
                if not isinstance(obj, dict) or obj.get("jsonrpc") != "2.0":
                    raise ValueError
                if "method" in obj and "id" not in obj:
                    continue
                if (
                    "method" in obj
                    or type(obj.get("id")) is not int
                    or obj["id"] != msg["id"]
                ):
                    raise ValueError
                if "error" in obj:
                    entry["outcome"] = "rpc_error"
                    raise ValueError
                result = obj.get("result")
                if not isinstance(result, dict):
                    raise ValueError
                if method == "initialize":
                    if result.get("protocolVersion") not in VERSIONS[:3]:
                        raise ValueError
                    headers["MCP-Protocol-Version"] = result["protocolVersion"]
                    if "mcp-session-id" in response.headers:
                        sid = response.headers["mcp-session-id"]
                        if not re.fullmatch(r"[!-~]{1,1024}", sid):
                            raise ValueError
                        headers["Mcp-Session-Id"] = sid
                entry["outcome"] = "accepted"
                return result
            raise ValueError

    async def request(number, method, params=None):
        msg = {"id": number, "method": method}
        if params is not None:
            msg["params"] = params
        return await send(msg)

    try:
        target = urlsplit(url)
        local = (
            target.scheme == "http"
            and target.hostname in ("127.0.0.1", "::1")
            and token_env is None
        )
        if (
            not target.hostname
            or target.username is not None
            or target.query
            or target.fragment
            or "\\" in url
            or any(c.isspace() for c in url)
            or (target.scheme != "https" and not local)
        ):
            raise ValueError
        if token_env is not None:
            token = os.environ.get(token_env, "")
            if not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token):
                report["error"] = "missing_or_invalid_token"
                return report
            headers["Authorization"] = "Bearer " + token
        async with httpx.AsyncClient(
            transport=transport,
            trust_env=True,
            follow_redirects=False,
            timeout=timeout,
        ) as client:
            try:
                await asyncio.wait_for(lifecycle(request, send, report), timeout)
            finally:
                if "Mcp-Session-Id" in headers:
                    try:
                        async with client.stream(
                            "DELETE", url, headers=headers, timeout=2
                        ) as resp:
                            report["cleanup_status"] = resp.status_code
                    except httpx.HTTPError:
                        report["cleanup_status"] = "unknown"
    except (
        httpx.HTTPError,
        httpx.InvalidURL,
        ValueError,
        PermissionError,
        asyncio.TimeoutError,
        RecursionError,
    ) as exc:
        report["error"] = type(exc).__name__
    for value in (token, headers.get("Mcp-Session-Id")):
        if value and any(value in name for name in report["tools"] or []):
            report.update(inventory="redacted", tools=None)
    return report
