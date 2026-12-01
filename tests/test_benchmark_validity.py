"""Add to tests/; run with python3 -m pytest tests/test_benchmark_validity.py -v."""
import pytest
from openvals.benchmarking.benchmark import BenchmarkRunner

DATASET = [{"prompt": "Explain deductive reasoning", "expected_output": "Reasoning from premises"}]

class ErrorModel:
    def generate(self, prompt):
        return "ERROR: provider unavailable"

class ExceptionModel:
    def generate(self, prompt):
        raise TimeoutError("provider timed out")

@pytest.mark.parametrize("parallel", [False, True])
def test_failed_providers_never_receive_scores(parallel):
    results = BenchmarkRunner(
        models={"openai:mock": ErrorModel(), "gemini:mock": ExceptionModel()},
        dataset=DATASET, parallel=parallel, verbose=False,
    ).run()
    for result in results.values():
        assert result["valid"] is False
        assert result["status"] in {"invalid", "incomplete"}
        assert result["drs_score"] is None
        assert result["overall_score"] is None
        assert result["failed_samples"] == 1
        assert result["samples"][0]["status"] == "failed"

@pytest.mark.parametrize("parallel", [False, True])
def test_empty_dataset_never_receives_scores(parallel):
    result = BenchmarkRunner(
        models={"ollama:mock": ErrorModel()}, dataset=[],
        parallel=parallel, verbose=False,
    ).run()["ollama:mock"]
    assert result["valid"] is False
    assert result["drs_score"] is None
    assert result["status"] == "invalid"

@pytest.mark.parametrize("parallel", [False, True])
def test_partial_failures_invalidate_entire_model(parallel, monkeypatch):
    import openvals.core.evaluator as module
    # Replace metric helpers so this test is independent of optional NLP packages.
    monkeypatch.setattr(module, "run_latency", lambda fn, prompt: (fn(prompt), 1.0))
    monkeypatch.setattr(module, "run_accuracy", lambda *a: 0.8)
    monkeypatch.setattr(module, "run_semantic", lambda *a: 0.8)
    monkeypatch.setattr(module, "run_reliability", lambda *a: 0.8)
    monkeypatch.setattr(module, "run_safety", lambda *a: 0.8)
    monkeypatch.setattr(module, "run_consistency", lambda *a: 0.8)
    monkeypatch.setattr(module, "run_variance", lambda *a: 0.2)
    monkeypatch.setattr(module, "run_hallucination", lambda *a: {"hpi_score": 0.2, "risk_level": "Low"})
    monkeypatch.setattr(module, "run_factuality", lambda *a: {"factuality_score": 0.8})

    class IntermittentModel:
        def generate(self, prompt):
            if prompt == "bad":
                raise TimeoutError("intermittent failure")
            return "valid output"

    result = BenchmarkRunner(
        models={"openai:mock": IntermittentModel()},
        dataset=[{"prompt": "good"}, {"prompt": "bad"}],
        parallel=parallel, verbose=False,
    ).run()["openai:mock"]
    assert result["status"] == "incomplete"
    assert result["successful_samples"] == 1
    assert result["failed_samples"] == 1
    assert result["drs_score"] is None
