"""Fail closed on local runtime state in source control or distributions."""

import subprocess
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

PRIVATE = {
    ".openvals",
    "outputs",
    "output",
    "reports",
    "rag-runs",
    "charts",
    "sessions",
    "logs",
    "evaluations-local",
    "inventory",
    "evaluations",
    "__pycache__",
}
FILES = {
    "openvals.inventory.json",
    "openvals.rag.json",
    ".mcp.json",
    "mcp.json",
    "inventory.json",
    "snapshot.json",
    "vector-check.json",
    "probabilities.json",
    "labels.json",
    "blind-review.json",
    "labels.template.json",
    "report.csv",
    "report.json",
    "report.html",
}


def blocked(name):
    path = PurePosixPath(name)
    leaf = path.name
    return bool(
        PRIVATE.intersection(path.parts)
        or leaf in FILES
        or leaf.endswith(("-inventory.json", ".log", ".pyc"))
        or (leaf.startswith(".env") and leaf != ".env.example")
    )


def main():
    names = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
    errors = ["tracked: " + n for n in names if blocked(n)]
    for pattern in ("*.whl", "*.tar.gz"):
        paths = list(Path("dist").glob(pattern))
        if len(paths) != 1:
            errors.append("Expected exactly one " + pattern)
            continue
        path = paths[0]
        if pattern == "*.whl":
            with zipfile.ZipFile(path) as z:
                members = z.namelist()
        else:
            with tarfile.open(path) as t:
                members = t.getnames()
        errors.extend(
            f"{path}: {n}" for n in members if blocked(n) or n.endswith(".bak.py")
        )
    if errors:
        raise SystemExit("\n".join(errors))
    print("Tracked files, wheel and source archive passed runtime artifact checks.")


if __name__ == "__main__":
    main()
