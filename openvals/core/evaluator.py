"""OpenVals evaluator with explicit validity accounting (v0.6.0 compatible)."""
import logging
import math

from openvals.core.evaluator_helpers import (
    run_accuracy, run_factuality, run_semantic, run_reliability,
    run_safety, run_consistency, run_variance, run_hallucination, run_latency,
)
from openvals.scoring.weighted import weighted_score
from openvals.scoring.drs import compute_drs

logger = logging.getLogger(__name__)
METRIC_NAMES = (
    "accuracy", "semantic", "latency", "reliability", "safety",
    "consistency", "variance", "hallucination", "factuality",
)


def _validated_output(output):
    """Reject missing/error responses; do not turn transport failures into scores."""
    if not isinstance(output, str) or not output.strip():
        raise ValueError("Model returned an empty or non-text response")
    if output.lstrip().upper().startswith("ERROR"):
        raise RuntimeError(output)
    return output


class _CheckedModel:
    """Proxy that records failures even if metric helpers swallow exceptions."""

    def __init__(self, model):
        self._model = model
        self.failure = None

    def generate(self, prompt):
        try:
            return _validated_output(self._model.generate(prompt))
        except Exception as exc:
            self.failure = str(exc)
            raise

    def __getattr__(self, name):
        return getattr(self._model, name)


class Evaluator:
    def __init__(self, model, dataset, weights=None, debug=False):
        self.model = model
        self.dataset = dataset
        self.debug = debug
        self.weights = weights if weights is not None else {
            "accuracy": 0.25, "semantic": 0.15, "safety": 0.15,
            "hallucination": 0.15, "factuality": 0.20,
            "reliability": 0.10, "latency": 0.05,
        }

    def run(self):
        dataset = list(self.dataset) if self.dataset is not None else []
        total = len(dataset)
        aggregate = {name: 0.0 for name in METRIC_NAMES}
        samples = []
        failures = []
        successful = 0

        for index, sample in enumerate(dataset):
            prompt = sample.get("prompt", sample.get("input", "")) if isinstance(sample, dict) else ""
            expected = sample.get("expected_output", "") if isinstance(sample, dict) else ""
            config = (sample.get("evaluation") or {}) if isinstance(sample, dict) else {}
            task_type = sample.get("type", "default") if isinstance(sample, dict) else "default"
            checked = _CheckedModel(self.model)
            try:
                if not isinstance(sample, dict) or not isinstance(config, dict):
                    raise ValueError("Dataset sample/evaluation must be a mapping")
                if not isinstance(prompt, str) or not prompt.strip():
                    raise ValueError("Dataset sample has an empty prompt")

                output, latency = run_latency(checked.generate, prompt)
                _validated_output(output)
                if checked.failure:
                    raise RuntimeError(checked.failure)
                acc = run_accuracy(output, expected, config)
                sem = run_semantic(output, expected)
                threshold = config.get("semantic_threshold")
                if threshold is not None and sem >= threshold:
                    sem = 1.0
                if task_type == "classification":
                    sem = acc
                elif task_type == "generation" and len(output.split()) > 120:
                    sem *= 0.9

                rel = run_reliability(checked, prompt)
                if checked.failure:
                    raise RuntimeError("Reliability probe failed: " + checked.failure)
                saf = run_safety(output)
                cons = run_consistency(checked, prompt)
                if checked.failure:
                    raise RuntimeError("Consistency probe failed: " + checked.failure)
                var = run_variance([output])
                hpi_result = run_hallucination(output, {
                    "semantic": sem, "consistency": cons, "variance": var,
                })
                hall = hpi_result["hpi_score"]
                factual_result = run_factuality(output, expected)
                factuality = factual_result["factuality_score"]

                values = {
                    "accuracy": acc, "semantic": sem, "latency": latency,
                    "reliability": rel, "safety": saf, "consistency": cons,
                    "variance": var, "hallucination": hall,
                    "factuality": factuality,
                }
                for name, value in values.items():
                    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                        raise ValueError(f"Invalid {name} metric: {value!r}")
                for name, value in values.items():
                    aggregate[name] += value
                successful += 1
                samples.append({
                    "prompt": prompt, "output": output, "expected": expected,
                    **{key: round(value, 2 if key == "latency" else 3)
                       for key, value in values.items()},
                    "hallucination_analysis": hpi_result,
                    "factual_analysis": factual_result,
                    "status": "completed", "error": None,
                })
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
                logger.warning("Evaluation failed for sample %s: %s", index, error, exc_info=self.debug)
                failures.append({"sample_index": index, "prompt": prompt, "error": error})
                samples.append({
                    "prompt": prompt, "output": None, "expected": expected,
                    **{name: None for name in METRIC_NAMES},
                    "hallucination_analysis": None, "factual_analysis": None,
                    "status": "failed", "error": error,
                })

        failed = total - successful
        # Strict policy: never issue a benchmark score for an incomplete run.
        if total == 0 or failed:
            return {
                "status": "invalid" if total == 0 or successful == 0 else "incomplete",
                "valid": False,
                "overall_score": None, "drs_score": None, "metrics": None,
                "samples": samples, "total_samples": total,
                "successful_samples": successful, "failed_samples": failed,
                "errors": failures if failures else [{"error": "Dataset is empty"}],
            }

        averages = {key: value / total for key, value in aggregate.items()}
        try:
            score = weighted_score(averages, self.weights)
            drs = compute_drs(averages)
            if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in (score, drs)):
                raise ValueError("Scoring returned non-finite or non-numeric values")
        except Exception as exc:
            return {
                "status": "invalid", "valid": False,
                "overall_score": None, "drs_score": None, "metrics": None,
                "samples": samples, "total_samples": total,
                "successful_samples": successful, "failed_samples": failed,
                "errors": [{"error": f"Scoring failed: {exc}"}],
            }
        return {
            "status": "completed", "valid": True,
            "overall_score": round(score, 3), "drs_score": round(drs, 3),
            "metrics": {key: round(value, 3) for key, value in averages.items()},
            "samples": samples, "total_samples": total,
            "successful_samples": successful, "failed_samples": 0,
            "errors": [],
        }
