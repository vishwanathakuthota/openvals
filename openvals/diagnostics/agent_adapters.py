"""Explicit, dependency-free monitoring of supported agent entry points."""
from contextlib import aclosing
from .agents import AgentMonitor


class MonitoredAgent:
    """Use inside a with block. One execution or stream counts as one task."""
    def __init__(self, target, name, project=".", interval=15):
        self.target = target
        self.monitor = AgentMonitor(name, project, interval)
        if any(callable(getattr(target, key, None)) for key in ("kickoff", "kickoff_async", "akickoff")):
            self.interface = "crew"
        elif any(callable(getattr(target, key, None)) for key in ("invoke", "ainvoke")):
            self.interface = "runnable"
        else:
            raise TypeError("Expected a runnable or crew")
        self.monitor.interface = self.interface

    def __enter__(self):
        self.monitor.__enter__()
        return self

    def __exit__(self, *exc):
        return self.monitor.__exit__(*exc)

    def _method(self, *names):
        for name in names:
            fn = getattr(self.target, name, None)
            if callable(fn):
                return fn
        raise TypeError(f"Target lacks {names}")

    def invoke(self, *args, **kwargs):
        fn = self._method("kickoff" if self.interface == "crew" else "invoke")
        with self.monitor.task():
            return fn(*args, **kwargs)

    async def ainvoke(self, *args, **kwargs):
        fn = (self._method("akickoff", "kickoff_async") if self.interface == "crew"
              else self._method("ainvoke"))
        with self.monitor.task():
            return await fn(*args, **kwargs)

    def stream(self, *args, **kwargs):
        fn = self._method("stream")
        with self.monitor.task():
            yield from fn(*args, **kwargs)

    async def astream(self, *args, **kwargs):
        fn = self._method("astream")
        with self.monitor.task():
            async with aclosing(fn(*args, **kwargs)) as chunks:
                async for chunk in chunks:
                    yield chunk
