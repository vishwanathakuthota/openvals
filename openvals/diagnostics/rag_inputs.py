"""Validate local passage and reference data before model execution."""

import json
import re
from pathlib import Path
import httpx


def load_inputs(folder, dataset):
    if not folder or not dataset:
        raise ValueError("Supply both --documents and --dataset")
    docs = {}
    for p in sorted(Path(folder).iterdir()):
        if p.suffix.lower() not in (".txt", ".md"):
            continue
        if (
            p.is_symlink()
            or not p.is_file()
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", p.stem)
            or p.stem in docs
        ):
            raise ValueError("Use unique, simple document IDs and regular files")
        text = p.read_text(encoding="utf8").strip()
        if not text or len(text) > 2000:
            raise ValueError("Use nonempty passages up to 2000 characters")
        docs[p.stem] = text
    if not docs:
        raise ValueError("No TXT or Markdown passages")
    entries = json.loads(Path(dataset).read_text(encoding="utf8"))
    if not isinstance(entries, list) or not entries:
        raise ValueError("Expected a nonempty JSON array")
    cases = []
    seen = set()
    for n, row in enumerate(entries, 1):
        if not isinstance(row, dict):
            raise ValueError(f"Invalid case {n}")
        q, g, r = (row.get(k) for k in ("question", "expected", "reference"))
        if (
            not all(isinstance(s, str) and s.strip() for s in (q, r))
            or len(q) > 500
            or q.strip().casefold() in seen
        ):
            raise ValueError(
                f"Invalid or duplicate question or empty reference in case {n}"
            )
        if (
            not isinstance(g, list)
            or any(not isinstance(x, str) or x not in docs for x in g)
            or len(set(g)) != len(g)
            or (not g) != abstains(r)
        ):
            raise ValueError(f"Invalid expected IDs or UNKNOWN reference in case {n}")
        seen.add(q.strip().casefold())
        cases.append((q.strip(), g, r.strip()))
    return docs, cases


def abstains(answer):
    return answer.strip().casefold() in ("unknown", "unknown.")


def ready(models, docs, cases, k, cpu):
    if not 1 <= k <= len(docs):
        raise ValueError("Choose top-k between 1 and the document count")
    for m in models:
        if not re.fullmatch(
            r"[a-zA-Z0-9][a-zA-Z0-9_.-]*(?::[a-zA-Z0-9][a-zA-Z0-9_.-]*)?", m
        ):
            raise ValueError("Use local model names with optional tags")
    tags = [m if ":" in m else m + ":latest" for m in models]
    if len(tags) < 2 or len(set(tags[2:])) != len(tags[2:]):
        raise ValueError("Use distinct judges")
    if cpu:
        if not Path(
            "/Applications/Ollama.app/Contents/Resources/llama-server"
        ).is_file():
            raise ValueError("CPU backend unavailable")
        if any(
            len(q) + sum(sorted(map(len, docs.values()), reverse=True)[:k]) > 3500
            for q, _, _ in cases
        ):
            raise ValueError("Shorten CPU context or reduce top-k")
        for tag in tags:
            family, version = tag.split(":")
            if not (
                Path.home()
                / ".ollama/models/manifests/registry.ollama.ai/library"
                / family
                / version
            ).is_file():
                raise ValueError("Missing local manifest: " + tag)
    import chromadb

    with httpx.Client(trust_env=False, timeout=10) as c:
        available = {
            i["name"]: i["digest"]
            for i in c.get("http://127.0.0.1:11434/api/tags")
            .raise_for_status()
            .json()["models"]
        }
    missing = set(tags) - available.keys()
    if missing:
        raise ValueError("Missing Ollama models: " + ", ".join(sorted(missing)))
    return {m: available[t] for m, t in zip(models, tags)}
