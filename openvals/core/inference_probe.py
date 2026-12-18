"""Collect independent provider calls for shared evaluation metrics."""
from dataclasses import dataclass
from time import perf_counter


class ProbeError(RuntimeError):
    def __init__(self, attempt: int, completed: int, reason: str):
        self.attempt = attempt
        self.completed = completed
        super().__init__(f"Probe {attempt} failed ({completed} completed): {reason}")


@dataclass(frozen=True)
class Probe:
    output: str
    latency_ms: float


@dataclass(frozen=True)
class ProbeBatch:
    probes: tuple[Probe, ...]

    @property
    def outputs(self) -> tuple[str, ...]:
        return tuple(p.output for p in self.probes)

    @property
    def primary(self) -> Probe:
        return self.probes[0]

    @property
    def generation_calls(self) -> int:
        return len(self.probes)

    @property
    def total_latency_ms(self) -> float:
        return sum(p.latency_ms for p in self.probes)


class InferenceProbeManager:
    def __init__(self, model, runs: int = 3):
        if type(runs) is not int or runs < 2:
            raise ValueError("runs must be an integer >= 2")
        self.model = model
        self.runs = runs

    def collect(self, prompt: str) -> ProbeBatch:
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("prompt must be non-empty text")
        probes = []
        for attempt in range(1, self.runs + 1):
            start = perf_counter()
            try:
                output = self.model.generate(prompt)
                elapsed = (perf_counter() - start) * 1000
                if not isinstance(output, str) or not output.strip():
                    raise ValueError("Empty or non-text response")
                if output.lstrip().upper().startswith("ERROR:"):
                    raise ValueError("Provider returned an error response")
            except Exception as exc:
                raise ProbeError(attempt, len(probes), type(exc).__name__) from exc
            probes.append(Probe(output, elapsed))
        return ProbeBatch(tuple(probes))
