"""OpenVals benchmark orchestration with explicit invalid-run handling."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from openvals.core.evaluator import Evaluator


class BenchmarkRunner:
    def __init__(self, models, dataset, weights=None, debug=False,
                 parallel=False, max_workers=3, verbose=True):
        self.models = models
        self.dataset = dataset
        self.weights = weights
        self.debug = debug
        self.parallel = parallel
        self.max_workers = max_workers
        self.verbose = verbose

    @staticmethod
    def _empty_result(error="Benchmark did not complete"):
        return {
            "status": "invalid", "valid": False,
            "overall_score": None, "drs_score": None,
            "metrics": None, "samples": [],
            "total_samples": 0, "successful_samples": 0,
            "failed_samples": 0, "errors": [{"error": str(error)}],
        }

    def run(self):
        if not self.models:
            return {}
        # Freeze a generator once, so each model sees the same dataset.
        self.dataset = list(self.dataset) if self.dataset is not None else []
        if self.parallel:
            return self._run_parallel()
        return self._run_sequential()

    def _run_sequential(self):
        return {name: self._run_single_model(name, model)
                for name, model in self.models.items()}

    def _run_parallel(self):
        if not isinstance(self.max_workers, int) or self.max_workers < 1:
            raise ValueError("max_workers must be a positive integer")
        results = {}
        with ThreadPoolExecutor(max_workers=min(self.max_workers, len(self.models))) as executor:
            futures = {executor.submit(self._run_single_model, name, model): name
                       for name, model in self.models.items()}
            for future in as_completed(futures):
                name = futures[future]
                try:
                    results[name] = future.result()
                except Exception as exc:
                    results[name] = self._empty_result(exc)
        # Preserve the input order even when execution finishes out of order.
        return {name: results[name] for name in self.models}

    def _run_single_model(self, name, model):
        if self.verbose:
            print(f"\n🚀 Running model: {name}")
        try:
            result = Evaluator(
                model=model, dataset=self.dataset,
                weights=self.weights, debug=self.debug,
            ).run()
            if not isinstance(result, dict):
                return self._empty_result(f"{name} returned an invalid evaluation result")
            if result.get("valid") is not True or result.get("status") != "completed":
                result = dict(result)
                result.update({"valid": False, "overall_score": None, "drs_score": None})
                result.setdefault("status", "invalid")
            if self.debug:
                print(f"DEBUG RESULT [{name}]: {result}")
            return result
        except Exception as exc:
            if self.verbose:
                print(f"❌ Evaluation failed for {name}: {exc}")
            return self._empty_result(exc)
