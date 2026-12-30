"""Paths for private, user-level runtime data."""
import os
from pathlib import Path


def runtime_root():
    return Path(os.environ.get("OPENVALS_HOME") or "~/.openvals").expanduser().resolve()


def create_output_structure():
    base = runtime_root()
    for name in ("reports", "charts", "inventory", "evaluations", "sessions", "logs"):
        (base / name).mkdir(parents=True, exist_ok=True, mode=0o700)
    return base
