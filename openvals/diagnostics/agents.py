"""Opt-in local worker telemetry. One atomic snapshot per worker."""
import json
import os
import re
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

import psutil
import typer

DIRECTORY = ".openvals/agents"
NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,79}")


class AgentMonitor:
    def __init__(self, name, project=".", interval=15):
        if not NAME.fullmatch(name) or not 1 <= interval <= 60:
            raise ValueError("Invalid worker name or heartbeat interval")
        self.name = name
        self.interval = interval
        self.path = Path(project) / DIRECTORY / (uuid.uuid4().hex + ".json")
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.active = self.completed = self.failed = 0
        self.thread = threading.Thread(target=self._loop, daemon=True)

    def _write(self):
        with self.lock:
            tmp = self.path.with_suffix(".tmp")
            data = dict(name=self.name, interface=getattr(self, "interface", "manual"), heartbeat=time.time(), active=self.active,
                        completed=self.completed, failed=self.failed,
                        stopped=self.stop.is_set(), pid=os.getpid(),
                        rss_bytes=self.process.memory_info().rss,
                        cpu_seconds=sum(self.process.cpu_times()[:2]))
            tmp.write_text(json.dumps(data), encoding="utf8")
            tmp.replace(self.path)

    def _loop(self):
        while not self.stop.wait(self.interval):
            self._write()

    def __enter__(self):
        if self.thread.ident is not None:
            raise RuntimeError("Use a new monitor for each session")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.process = psutil.Process()
        self._write()
        self.thread.start()
        return self

    @contextmanager
    def task(self):
        with self.lock:
            if not self.thread.is_alive() or self.stop.is_set():
                raise RuntimeError("Monitor is inactive")
            self.active += 1
            self._write()
        success = False
        try:
            yield
            success = True
        finally:
            with self.lock:
                self.active -= 1
                self.completed += int(success)
                self.failed += int(not success)
                self._write()

    def __exit__(self, *exc):
        self.stop.set()
        self.thread.join()
        self._write()


def workers(project, now=None):
    result = []
    invalid = 0
    for path in sorted((Path(project) / DIRECTORY).glob("*.json")):
        try:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 8192:
                raise ValueError
            data = json.loads(path.read_bytes())
            if not NAME.fullmatch(data["name"]) or type(data["stopped"]) is not bool:
                raise ValueError
            fields = ("pid", "active", "completed", "failed", "rss_bytes")
            metrics = {k: data[k] for k in fields}
            if any(type(v) is not int or v < 0 for v in metrics.values()):
                raise ValueError
            age = (time.time() if now is None else now) - data["heartbeat"]
            cpu = float(data["cpu_seconds"])
            if not 0 <= cpu < float("inf") or not 0 <= age < float("inf"):
                raise ValueError
            state = ("stopped" if data["stopped"] else "stale" if age > 120
                     else "busy" if data["active"] else "idle")
            interface = data.get("interface", "manual")
            if interface not in ("manual", "crew", "runnable") or not re.fullmatch("[a-f0-9]{32}", path.stem):
                raise ValueError
            result.append(dict(kind="agent", name=data["name"], state=state,
                               source="AgentMonitor", interface=interface, instance=path.stem,
                               age_seconds=round(age, 2), cpu_seconds=cpu, **metrics))
        except (OSError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
            invalid += 1
    return result, invalid


def agents_command(project: Path = typer.Option(Path("."), exists=True, file_okay=False),
                   watch: int = typer.Option(0, min=0)):
    """Show worker snapshots. Use --watch 5 to refresh every five seconds."""
    while True:
        rows, invalid = workers(project)
        typer.echo(f"{time.ctime()} | {len(rows)} sessions | {invalid} invalid")
        for row in rows:
            typer.echo("{name} ({interface}) [{instance}] {state} active={active} done={completed} "
                       "failed={failed} age={age_seconds}s RSS={rss_bytes}B "
                       "CPU={cpu_seconds}s".format(**row))
        if not watch:
            return
        time.sleep(watch)
