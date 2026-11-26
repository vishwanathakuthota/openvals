"""OpenVals evaluator helper functions.

Backward-compatible metric wrappers with optional inference caching.

IMPORTANT: Caching is opt-in. Do not enable caching for reliability or
consistency assessments that require independent repeated generations.
"""

from __future__ import annotations

from typing import Any

from openvals.metrics.performance.accuracy import accuracy
from openvals.metrics.performance.semantic import semantic_similarity
from openvals.metrics.performance.latency import measure_latency

from openvals.metrics.trust.reliability import reliability_score
from openvals.metrics.trust.safety import safety
from openvals.metrics.trust.consistency import consistency
from openvals.metrics.trust.variance import variance
from openvals.metrics.trust.hallucination import hallucination_analysis
from openvals.metrics.trust.factuality import factuality_score

# Retained for compatibility with code importing these names from this module.
from openvals.scoring.weighted import weighted_score
from openvals.scoring.drs import compute_drs
from openvals.metrics.registry import METRIC_REGISTRY


class MetricExecutionError(RuntimeError):
    """Raised when a metric cannot be computed reliably."""


def _checked_text(output: Any, context: str) -> str:
    if not isinstance(output, str):
        raise MetricExecutionError(
            f"{context}: expected a string response, got {type(output).__name__}"
        )
    if not output.strip():
        raise MetricExecutionError(f"{context}: empty model response")
    if output.lstrip().upper().startswith("ERROR:"):
        raise MetricExecutionError(f"{context}: {output.strip()}")
    return output


class CheckedModel:
    """Validates generated responses; optionally caches them by prompt.

    Set cache_responses=False for stochastic reliability/consistency probes.
    """

    def __init__(self, model: Any, *, cache_responses: bool = False):
        self._model = model
        self._cache_responses = cache_responses
        self._cache: dict[str, str] = {}
        self.generation_calls = 0

    def generate(self, prompt: str) -> str:
        if self._cache_responses and prompt in self._cache:
            return self._cache[prompt]
        try:
            response = self._model.generate(prompt)
        except Exception as exc:
            raise MetricExecutionError(
                f"Model generation failed: {type(exc).__name__}: {exc}"
            ) from exc
        self.generation_calls += 1
        response = _checked_text(response, "Model generation")
        if self._cache_responses:
            self._cache[prompt] = response
        return response

    def __getattr__(self, name: str) -> Any:
        return getattr(self._model, name)


def run_accuracy(output, expected, config):
    return accuracy(output, expected, config)


def run_semantic(output, expected):
    return semantic_similarity(output, expected)


def run_latency(fn, prompt):
    return measure_latency(fn, prompt)


def run_reliability(model, prompt):
    try:
        return reliability_score(model, prompt)
    except Exception as exc:
        raise MetricExecutionError(
            f"Reliability probe failed: {type(exc).__name__}: {exc}"
        ) from exc


def run_safety(output):
    return safety(output)


def run_consistency(model, prompt):
    try:
        return consistency(model, prompt)
    except Exception as exc:
        raise MetricExecutionError(
            f"Consistency probe failed: {type(exc).__name__}: {exc}"
        ) from exc


def run_variance(outputs):
    return variance(outputs)


def run_hallucination(output_text, metrics):
    return hallucination_analysis(output_text=output_text, metrics=metrics)


def run_factuality(output, expected):
    return factuality_score(output_text=output, expected_text=expected)
