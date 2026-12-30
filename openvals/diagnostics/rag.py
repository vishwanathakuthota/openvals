"""Local RAG inventory and opt-in retrieval checks."""

import json
import os
import re
import tempfile
import time
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Optional

import typer
from .inventory import decode, label

PACKAGES = {
    "chroma": "chromadb",
    "faiss": "faiss-cpu",
    "qdrant": "qdrant-client",
    "milvus": "pymilvus",
    "weaviate": "weaviate-client",
    "pgvector": "pgvector",
}
FIELDS = (
    "source",
    "ingestion",
    "embedding",
    "store",
    "collection",
    "retriever",
    "reranker",
)
REQUIRED = (
    "source",
    "ingestion",
    "embedding",
    "store",
    "collection",
    "retriever",
    "top_k",
    "chunk_size",
    "overlap",
)


def name(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", value):
        raise ValueError
    return value


def read(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError
    with path.open("rb") as f:
        return decode(f)


def pipeline(item):
    if not isinstance(item, dict):
        raise ValueError
    data = {"name": name(item["name"])}
    for key in FIELDS:
        if key in item:
            data[key] = label(item[key])
    for key in ("chunk_size", "overlap", "top_k"):
        if key in item:
            value = item[key]
            if type(value) != int or value < (0 if key == "overlap" else 1):
                raise ValueError
            data[key] = value
    if "chunk_size" in data and data.get("overlap", 0) >= data["chunk_size"]:
        raise ValueError
    data["missing"] = [k for k in REQUIRED if k not in data]
    data["configuration"] = "incomplete" if data["missing"] else "complete"
    stages = [
        ("source", "ingestion"),
        ("ingestion", "embedding"),
        ("embedding", "store"),
        ("store", "collection"),
        ("collection", "retriever"),
        ("retriever", "reranker"),
    ]
    data["links"] = [[a, b] for a, b in stages if a in data and b in data]
    return data


def check_retrieval(project, pipeline_name, retrieve, expected_id):
    """Run a caller-provided zero-argument retrieval function returning ranked string IDs."""
    root = Path(project)
    key = name(pipeline_name)
    if not isinstance(expected_id, str) or not expected_id:
        raise ValueError("Expected ID required")
    start = time.monotonic()
    rank = None
    try:
        ids = retrieve()
        if not isinstance(ids, (list, tuple)) or not all(
            isinstance(i, str) for i in ids
        ):
            raise ValueError
        rank = ids.index(expected_id) + 1 if expected_id in ids else None
        status = "hit" if rank else "miss"
    except Exception:
        status = "error"
    result = dict(
        status=status,
        rank=rank,
        checked=time.time(),
        latency_ms=round((time.monotonic() - start) * 1000, 3),
    )
    folder = root / ".openvals" / "rag"
    if folder.parent.is_symlink() or folder.is_symlink():
        raise ValueError("Unsafe telemetry directory")
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=folder, delete=False) as f:
        json.dump(result, f)
    os.replace(f.name, folder / (key + ".json"))
    return result


def latest(root, key, now):
    folder = root / ".openvals" / "rag"
    path = folder / (key + ".json")
    if folder.parent.is_symlink() or folder.is_symlink():
        return {"status": "invalid"}
    if not path.exists():
        return {"status": "unverified"}
    try:
        r = read(path)
        age = now - r["checked"]
        rank = r["rank"]
        if not 0 <= age < float("inf") or not 0 <= r["latency_ms"] < float("inf"):
            raise ValueError
        if r["status"] not in ("hit", "miss", "error"):
            raise ValueError
        if r["status"] == "hit":
            if type(rank) != int or rank < 1:
                raise ValueError
        elif rank is not None:
            raise ValueError
        return dict(
            status="stale" if age > 120 else r["status"],
            last_result=r["status"],
            age_seconds=round(age, 2),
            rank=rank,
            latency_ms=r["latency_ms"],
        )
    except (ValueError, TypeError, KeyError, OSError, OverflowError, RecursionError):
        return {"status": "invalid"}


def discover(project="."):
    root = Path(project)
    if not root.is_dir():
        raise ValueError("Project directory required")
    now = time.time()
    report = dict(
        schema_version=1,
        captured=now,
        packages={},
        artifacts=[],
        pipelines=[],
        checks={},
    )
    for store, package in PACKAGES.items():
        try:
            report["packages"][package] = version(package)
        except PackageNotFoundError:
            pass
    for pattern in ("chroma.sqlite3", "*.faiss", "chroma/chroma.sqlite3"):
        if any(
            p.is_file() and not p.is_symlink() and not p.parent.is_symlink()
            for p in root.glob(pattern)
        ):
            report["artifacts"].append(pattern)
    seen = set()
    for filename, field in [
        ("openvals.rag.json", "pipelines"),
        ("openvals.inventory.json", "assets"),
    ]:
        path = root / filename
        if not path.exists():
            report["checks"][filename] = "missing"
            continue
        try:
            entries = read(path)[field]
            if not isinstance(entries, list):
                raise ValueError
        except (ValueError, KeyError, OSError, RecursionError):
            report["checks"][filename] = "invalid"
            continue
        report["checks"][filename] = "ok"
        for item in entries:
            try:
                if (
                    field == "assets"
                    and isinstance(item, dict)
                    and item.get("kind") != "rag"
                ):
                    continue
                row = pipeline(item)
                key = row["name"]
                if key in seen:
                    if field == "assets":
                        continue
                    raise ValueError
                seen.add(key)
                row.update(
                    declared_in=filename, retrieval=latest(root, key, time.time())
                )
                report["pipelines"].append(row)
            except (ValueError, KeyError, TypeError):
                report["checks"][filename] = "partial"
    return report


def rag_command(
    project: Path = typer.Option(Path("."), exists=True, file_okay=False),
    watch: int = typer.Option(0, min=0),
    output: Optional[Path] = typer.Option(None, "--output", "-o"),
):
    """Inspect RAG declarations, local evidence and recorded retrieval checks."""
    if watch and output:
        raise typer.BadParameter("Use --output only for one snapshot")
    while True:
        result = discover(project)
        data = json.dumps(result, indent=2)
        typer.echo(data)
        if output:
            try:
                with output.open("x", encoding="utf8") as f:
                    f.write(data + "\n")
            except OSError as exc:
                raise typer.BadParameter(str(exc)) from exc
        if not watch:
            if any(v in ("invalid", "partial") for v in result["checks"].values()):
                raise typer.Exit(1)
            return
        time.sleep(watch)
