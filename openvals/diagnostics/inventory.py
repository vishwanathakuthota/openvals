"""Local AI inventory. Never execute project configuration."""
import http.client
import json
import os
import re
import time
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Optional

import psutil
import typer

from openvals.diagnostics.system import get_detailed_system_profile

LIMIT = 2**20
SERVICES = {"ollama": "runtime", "qdrant": "vector_store",
            "weaviate": "vector_store", "milvus": "vector_store",
            "claude": "agent_client", "codex": "agent_client"}


def decode(stream):
    data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError
    obj = json.loads(data)
    if not isinstance(obj, dict):
        raise ValueError
    return obj


def ollama(endpoint):
    conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=2)
    try:
        conn.request("GET", "/api/" + endpoint)
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError
        models = decode(response)["models"]
        if not isinstance(models, list):
            raise ValueError
        return {label(m["name"]) for m in models}
    finally:
        conn.close()


def label(value):
    if not isinstance(value, str) or not re.fullmatch(r"[\w .:/@+-]{1,160}", value):
        raise ValueError
    if "://" in value or not value.strip():
        raise ValueError
    return value


def activity(entry, now):
    stamp = entry.get("heartbeat_unix")
    if type(stamp) not in (float, int) or not 0 <= now - stamp <= 120:
        return "configured"
    tasks = entry.get("active_tasks")
    if type(tasks) is int and tasks >= 0:
        return "busy" if tasks else "idle"
    return "running"


def scan(project=Path(".")):
    root = Path(project)
    if not root.is_dir():
        raise ValueError("Project must be a directory")
    now = time.time()
    rows, checks = [], {}

    def add(kind, name, state, source):
        rows.append(dict(kind=kind, name=name, state=state, source=source))

    def check(source, read):
        try:
            result = read()
        except FileNotFoundError:
            checks[source] = "missing"
        except (OSError, ValueError, TypeError, KeyError, OverflowError,
                RecursionError, http.client.HTTPException, psutil.Error):
            checks[source] = "unavailable or invalid"
        else:
            checks[source] = "ok"
            return result

    hardware = check("hardware", get_detailed_system_profile)
    if hardware:
        hardware["cpu_count"] = os.cpu_count() or psutil.cpu_count()
        hardware["memory_gb"] = round(psutil.virtual_memory().total / 2**30, 2)
    for package in ("crewai", "langgraph", "llama-index-core", "langchain",
                    "chromadb", "faiss-cpu", "mcp", "transformers", "vllm"):
        try:
            release = version(package)
        except PackageNotFoundError:
            continue
        add("package", package, "installed", "Python " + release)

    def processes():
        return {(p.info["name"] or "").lower().removesuffix(".exe")
                for p in psutil.process_iter(["name"])}

    for name in sorted(check("process names", processes) or []):
        if name in SERVICES:
            add(SERVICES[name], name, "running", "process name")

    installed = check("Ollama tags", lambda: ollama("tags"))
    loaded = check("Ollama ps", lambda: ollama("ps"))
    for name in sorted((installed or set()) | (loaded or set())):
        add("model", name, "loaded" if name in (loaded or ()) else "installed", "Ollama")

    def config(path):
        if path.is_symlink() or not path.is_file():
            raise FileNotFoundError
        with path.open("rb") as stream:
            return decode(stream)

    for filename, key in ((".mcp.json", "mcpServers"), (".cursor/mcp.json", "mcpServers"),
                          (".vscode/mcp.json", "servers")):
        def servers():
            mapping = config(root / filename)[key]
            if not isinstance(mapping, dict):
                raise ValueError
            return [(label(k), v.get("disabled") is True) for k, v in mapping.items()
                    if isinstance(v, dict)]

        for name, disabled in check(filename, servers) or []:
            add("mcp", name, "disabled" if disabled else "configured", filename)

    manifest = "openvals.inventory.json"

    def declared():
        entries = config(root / manifest)["assets"]
        if not isinstance(entries, list):
            raise ValueError
        result = []
        for entry in entries:
            if not isinstance(entry, dict) or entry.get("kind") not in (
                    "agent", "rag", "mcp", "model", "vector_store", "embedding", "tool"):
                raise ValueError
            result.append((entry["kind"], label(entry["name"]), activity(entry, now)))
        return result

    for kind, name, state in check(manifest, declared) or []:
        add(kind, name, state, manifest)
    for pattern in ("*.gguf", "*.safetensors", "models/*.gguf", "models/*.safetensors"):
        for path in root.glob(pattern):
            if path.is_file() and not path.is_symlink():
                name = check("model filenames", lambda: label(path.name))
                if name:
                    add("weight_file", name, "present", pattern)
    if (root / "chroma.sqlite3").is_file():
        add("vector_store", "Chroma", "file present", "chroma.sqlite3")
    from openvals.diagnostics.agents import workers
    sessions, invalid = workers(root)
    rows.extend(sessions)
    checks["agent sessions"] = f"{invalid} invalid" if invalid else "ok"
    return dict(schema_version=1, captured_unix=now, hardware=hardware,
                observations=rows, checks=checks)


def scan_command(project: Path = typer.Option(Path("."), exists=True, file_okay=False),
                 output: Optional[Path] = typer.Option(None, "--output", "-o")):
    """Inspect local AI assets and save an optional JSON snapshot."""
    report = scan(project)
    if output:
        try:
            with output.open("x", encoding="utf8") as stream:
                json.dump(report, stream, indent=2)
        except OSError as exc:
            raise typer.BadParameter(str(exc)) from exc
    hw = report["hardware"]
    if hw:
        typer.echo(f"{hw['machine']} | {hw['cpu_count'] or 'unknown'} logical CPUs | "
                   f"{hw['memory_available_gb']} of {hw['memory_gb']} GiB RAM available | "
                   f"{hw['disk']['free_gb']} GiB free (cwd) | {hw['gpu']}")
    typer.echo("ASSET             STATE          NAME  (EVIDENCE)")
    for row in report["observations"]:
        typer.echo("{kind:17} {state:14} {name}  ({source})".format(**row))
    for source, status in report["checks"].items():
        if status != "ok":
            typer.echo(f"{source}: {status}")
