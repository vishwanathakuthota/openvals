"""Explicit loopback-only vector metadata checks. No document or vector reads."""

import json
import time
import httpx


def read(client, path):
    with client.stream(
        "GET", path, headers={"Accept-Encoding": "identity"}
    ) as response:
        response.raise_for_status()
        if response.headers.get("content-encoding", "identity") != "identity":
            raise ValueError
        body = bytearray()
        for chunk in response.iter_bytes():
            if len(body) + len(chunk) > 1048576:
                raise ValueError
            body.extend(chunk)
    return json.loads(body)


def probe(engine, port, transport=None):
    if (
        engine not in ("chroma", "qdrant")
        or type(port) != int
        or not 1 <= port <= 65535
    ):
        raise ValueError("Expected a supported engine and local TCP port")
    start = time.monotonic()
    result = dict(
        engine=engine, port=port, stage="identity", confirmed=False, collections=None
    )
    try:
        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}",
            timeout=3,
            trust_env=False,
            follow_redirects=False,
            transport=transport,
        ) as client:
            obj = read(client, "/api/v2/heartbeat" if engine == "chroma" else "/")
            if not isinstance(obj, dict):
                raise ValueError
            if engine == "chroma":
                if type(obj.get("nanosecond heartbeat")) != int:
                    raise ValueError
            elif obj.get("title") != "qdrant - vector search engine" or not isinstance(
                obj.get("version"), str
            ):
                raise ValueError
            result.update(confirmed=True, stage="metadata")
            if engine == "chroma":
                count = read(
                    client,
                    "/api/v2/tenants/default_tenant/databases/default_database/collections_count",
                )
                if type(count) != int or count < 0:
                    raise ValueError
            else:
                data = read(client, "/collections")
                items = data["result"]["collections"]
                if (
                    data["status"] != "ok"
                    or not isinstance(items, list)
                    or not all(
                        isinstance(x, dict) and isinstance(x.get("name"), str)
                        for x in items
                    )
                ):
                    raise ValueError
                count = len(items)
            result.update(status="responsive", collections=count, stage="complete")
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        result.update(
            http_status=code,
            status={401: "authentication required", 403: "forbidden"}.get(
                code, "HTTP error"
            ),
        )
    except httpx.TimeoutException:
        result["status"] = "timeout"
    except httpx.RequestError:
        result["status"] = "unavailable"
    except (ValueError, TypeError, KeyError, RecursionError):
        result["status"] = "unexpected response"
    result["elapsed_ms"] = round((time.monotonic() - start) * 1000, 2)
    return result
