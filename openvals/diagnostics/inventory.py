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
SERVICES = {
    "postgres": "database",
    "mysqld": "database",
    "mongod": "database",
    "redis-server": "database",
    "ollama": "runtime",
    "qdrant": "vector_store",
    "weaviate": "vector_store",
    "milvus": "vector_store",
    "claude": "agent_client",
    "codex": "agent_client",
}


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
        result = {}
        for m in models:
            size = m.get("size")
            params = (
                (m.get("details") or {}).get("parameter_size")
                if isinstance(m.get("details"), dict)
                else None
            )
            result[label(m["name"])] = dict(
                size_bytes=size if type(size) == int and size >= 0 else None,
                parameters=(
                    params
                    if isinstance(params, str)
                    and re.fullmatch(r"[0-9.]{1,15}[KMBT]?", params)
                    else None
                ),
            )
        return result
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


def scan(project=Path("."), include_ips=False):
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
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            OverflowError,
            RecursionError,
            http.client.HTTPException,
            psutil.Error,
        ):
            checks[source] = "unavailable or invalid"
        else:
            checks[source] = "ok"
            return result

    hardware = check("hardware", get_detailed_system_profile)
    if hardware:
        hardware["cpu_count"] = os.cpu_count() or psutil.cpu_count()
        hardware["memory_gb"] = round(psutil.virtual_memory().total / 2**30, 2)
    for package in (
        "crewai",
        "langgraph",
        "llama-index-core",
        "langchain",
        "chromadb",
        "faiss-cpu",
        "mcp",
        "transformers",
        "vllm",
    ):
        try:
            release = version(package)
        except PackageNotFoundError:
            continue
        add("package", package, "installed", "Python " + release)

    def processes():
        return {
            (p.info["name"] or "").lower().removesuffix(".exe")
            for p in psutil.process_iter(["name"])
        }

    for name in sorted(check("process names", processes) or []):
        if name in SERVICES:
            add(SERVICES[name], name, "running", "process name")

    installed = check("Ollama tags", lambda: ollama("tags"))
    loaded = check("Ollama ps", lambda: ollama("ps"))
    for name in sorted(set(installed or ()) | set(loaded or ())):
        add(
            "model", name, "loaded" if name in (loaded or ()) else "installed", "Ollama"
        )

        for source in (installed, loaded):
            if isinstance(source, dict) and name in source:
                rows[-1].update(source[name])
                break

    def config(path):
        if path.is_symlink() or not path.is_file():
            raise FileNotFoundError
        with path.open("rb") as stream:
            return decode(stream)

    for filename, key in (
        (".mcp.json", "mcpServers"),
        (".cursor/mcp.json", "mcpServers"),
        (".vscode/mcp.json", "servers"),
    ):

        def servers():
            mapping = config(root / filename)[key]
            if not isinstance(mapping, dict):
                raise ValueError
            return [
                (label(k), v.get("disabled") is True)
                for k, v in mapping.items()
                if isinstance(v, dict)
            ]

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
                "agent",
                "rag",
                "mcp",
                "model",
                "vector_store",
                "embedding",
                "tool",
                "database",
                "database_pipeline",
                "etl_pipeline",
                "etl_scheduler",
                "model_provider",
                "inference_provider",
                "integration",
            ):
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
    from .rag import discover

    rag = check("RAG discovery", lambda: discover(root))
    if rag:
        checks["openvals.rag.json"] = rag["checks"]["openvals.rag.json"]
        for pipe in rag["pipelines"]:
            add(
                "rag_pipeline", pipe["name"], pipe["configuration"], pipe["declared_in"]
            )
        for pattern in rag["artifacts"]:
            if pattern != "chroma.sqlite3":
                add("vector_artifact", pattern, "present", "project")
        for pkg, ver in rag["packages"].items():
            if not any(r["kind"] == "package" and r["name"] == pkg for r in rows):
                add("package", pkg, "installed", "Python " + ver)
    for filename, kind in [
        ("dbt_project.yml", "database_pipeline"),
        ("airflow.cfg", "etl_scheduler"),
        ("prefect.yaml", "etl_pipeline"),
    ]:
        path = root / filename
        if path.is_file() and not path.is_symlink():
            add(kind, filename, "file present", "project")
    history = root / "rag-runs"
    if history.is_dir() and not history.is_symlink():

        def runs():
            from itertools import islice

            with os.scandir(history) as entries:
                dirs = list(islice(entries, 101))
            if len(dirs) > 100:
                checks["run limit"] = "partial (first 100 entries)"
            for item in dirs[:100]:
                if item.is_dir(follow_symlinks=False) and re.fullmatch(
                    "[a-f0-9]{32}", item.name
                ):
                    path = Path(item.path)
                    if (path / "openvals.rag.json").is_file():
                        snapshot = discover(path)
                        source = "rag-runs/" + item.name
                        checks[source] = snapshot["checks"]["openvals.rag.json"]
                        for pipe in snapshot["pipelines"]:
                            if pipe["declared_in"] == "openvals.rag.json":
                                add("rag_run", pipe["name"], "recorded", source)

        check("RAG runs", runs)
    if include_ips:
        import socket, ipaddress

        for addresses in (check("interfaces", psutil.net_if_addrs) or {}).values():
            for a in addresses:
                if a.family in (socket.AF_INET, socket.AF_INET6):
                    ip = ipaddress.ip_address(a.address.split("%")[0])
                    if not ip.is_loopback:
                        add("local_ip", str(ip), "assigned", "local interface")
    return dict(
        schema_version=1,
        captured_unix=now,
        hardware=hardware,
        rag=rag,
        observations=rows,
        checks=checks,
    )


def scan_command(
    project: Path = typer.Option(Path("."), exists=True, file_okay=False),
    chroma_port: Optional[int] = typer.Option(
        None,
        "--chroma-port",
        min=1,
        max=65535,
        help="Check Chroma v2 on this loopback port.",
    ),
    qdrant_port: Optional[int] = typer.Option(
        None,
        "--qdrant-port",
        min=1,
        max=65535,
        help="Check Qdrant on this loopback port.",
    ),
    include_ips: bool = typer.Option(False, "--include-ips"),
    output: Optional[Path] = typer.Option(None, "--output", "-o"),
):
    """Inspect local AI assets and save an optional JSON snapshot."""
    from .vector_live import probe

    report = scan(project, include_ips)
    report["vector_checks"] = []
    for engine, port in (("chroma", chroma_port), ("qdrant", qdrant_port)):
        if port is None:
            continue
        check = probe(engine, port)
        report["vector_checks"].append(check)
        source = f"127.0.0.1:{port} ({check['stage']})"
        report["checks"][engine + " " + source] = (
            "ok" if check["status"] == "responsive" else check["status"]
        )
        if check["confirmed"]:
            if check["collections"] is not None:
                source += f" · {check['collections']} collections"
            report["observations"].append(
                dict(
                    kind="vector_store",
                    name=engine,
                    state=check["status"],
                    source=source,
                )
            )
    typer.echo(f"Project: {project.resolve()}")
    for kind in ("mcp", "rag", "rag_pipeline", "rag_run"):
        typer.echo(
            f"{kind}: {sum(r['kind']==kind for r in report['observations'])} observations"
        )
    if output:
        try:
            with output.open("x", encoding="utf8") as stream:
                json.dump(report, stream, indent=2)
        except OSError as exc:
            raise typer.BadParameter(str(exc)) from exc
    hw = report["hardware"]
    if hw:
        typer.echo(
            f"{hw['machine']} | {hw['cpu_count'] or 'unknown'} logical CPUs | "
            f"{hw['memory_available_gb']} of {hw['memory_gb']} GiB RAM available | "
            f"{hw['disk']['free_gb']} GiB free (cwd) | {hw['gpu']}"
        )
    typer.echo("ASSET             STATE          NAME  (EVIDENCE)")
    for row in report["observations"]:
        detail = ""
        if row.get("size_bytes") is not None:
            detail += f" {row['size_bytes']/2**30:.2f} GiB"
        if row.get("parameters"):
            detail += " " + row["parameters"] + " parameters"
        typer.echo("{kind:17} {state:14} {name}  ({source})".format(**row) + detail)
    for source, status in report["checks"].items():
        if status != "ok":
            typer.echo(f"{source}: {status}")
