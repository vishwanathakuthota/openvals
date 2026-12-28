# Benchmark models with OpenVals

Does a candidate model fix a known mistake without breaking a previously correct answer? This guide compares two models on the same questions, traces a score change to one answer and shows when to stop a comparison.

## Run a two-model comparison

Follow [Getting Started](getting-started.md) and activate your Python environment. This example extends [Model Evaluation](model-evaluation.md) and runs independently. It uses fixed answers so you can check the comparison without an API key or model server. Evaluation components may download weights on first use.

Save the following as `benchmark_demo.py`.

```python
from openvals.benchmarking.benchmark import BenchmarkRunner

dataset = [
    {"prompt": "What is the capital of France?", "expected_output": "Paris"},
    {"prompt": "What is the capital of Japan?", "expected_output": "Tokyo"},
]

class CapitalModel:
    def __init__(self, japan):
        self.japan = japan

    def generate(self, prompt):
        return self.japan if "Japan" in prompt else "Paris"

models = {"baseline": CapitalModel("Paris"), "candidate": CapitalModel("Tokyo")}
results = BenchmarkRunner(models=models, dataset=dataset, verbose=False).run()

for name, report in results.items():
    print(name, report["status"], report["successful_samples"], "/", report["total_samples"])
    if not report["valid"]:
        print(report["errors"])
        continue
    print("accuracy", report["metrics"]["accuracy"])
    for row in report["samples"]:
        if row["output"] != row["expected"]:
            print(row["prompt"], "got", row["output"], "expected", row["expected"])
```

Run the script from the same directory.

```bash
python benchmark_demo.py
```

The verified run printed these lines after startup.

```text
baseline completed 2 / 2
accuracy 0.5
What is the capital of Japan? got Paris expected Tokyo
candidate completed 2 / 2
accuracy 1.0
```

## Explain the difference

| Question | Reference | Baseline | Candidate |
| --- | --- | --- | --- |
| Capital of France | Paris | Paris | Paris |
| Capital of Japan | Tokyo | Paris | Tokyo |

Both models completed both questions. The candidate fixed the Japan answer and retained the correct France answer. That one change raised accuracy by 50 percentage points. The answers are scripted, so the result demonstrates the workflow only. It tells you nothing about performance on unseen questions.

The script uses exact text comparison to highlight mismatches. For open-ended responses, read the answer alongside its reference and check whether different wording preserves the meaning.

## Check that the runs are comparable

`BenchmarkRunner.run()` returns a report for each model name. The order follows the input mapping. To inspect aggregate scores, append the following code to the script.

```python
if not results or any(not r["valid"] for r in results.values()):
    raise SystemExit("Resolve failed evaluations before comparing scores.")

for name, report in results.items():
    print(name, "overall", report["overall_score"], "DRS", report["drs_score"])
```

To test the guard, replace `CapitalModel("Tokyo")` with `CapitalModel("")` and rerun. The candidate now returns an empty response for Japan.

| Model | Status | Valid | Overall score |
| --- | --- | --- | --- |
| baseline | completed | True | Available |
| candidate | incomplete | False | None |

This behavior was verified in both sequential and parallel runs. The wrong answer in the original baseline counted toward accuracy. The missing response prevented a complete evaluation. Inspect the candidate’s `errors`, fix the failure and rerun both models. Restore `"Tokyo"` before continuing.

## Compare local Ollama models from the CLI

This optional example requires a running Ollama server and two installed models. Use `ollama list` to find their exact names. Replace `mistral` and `llama3` below as needed, retaining the `ollama:` provider prefix.

```bash
ollama list
openvals validate-dataset finance
openvals benchmark --dataset finance --models ollama:mistral,ollama:llama3 --report --output reports/run-01/finance.html
```

Check that both intended models loaded. OpenVals skips duplicate model identifiers. After a successful run, open the two files in `reports/run-01/`.

| File | What to review |
| --- | --- |
| `finance.html` | Compare the overall results, Decision Reliability Score (DRS) and recommendation. |
| `sample_report_finance.html` | Inspect individual answers and identify which questions explain the differences. |

Choose a new output directory for every run. The sample report filename depends on the dataset, so changing only the dashboard filename can reuse the same sample report path.

The CLI ranks completed models by DRS, highest first. If a model evaluation is incomplete or invalid, the CLI cancels ranking, recommendations and report generation. The Python example above prints accuracy for each model separately. Its display order is independent of DRS.

## Make a fair comparison

- **Define acceptance criteria first.** For a finance task, check critical calculations individually even if a model ranks first overall.
- **Control the inputs.** Record the dataset revision, model tags, generation settings, OpenVals version and hardware. Change one factor at a time.
- **Measure timing separately.** Sequential execution is the default. Parallel runs (`--parallel` in the CLI or `parallel=True` in Python) can introduce competition for memory and compute. Repeat runs under the same load before comparing latency.
- **Check coverage and cost.** Include realistic edge cases and review the reference answers. Reliability and consistency checks can generate multiple calls per prompt.
- **Review before sharing.** Reports may include prompts, reference answers and model outputs. Remove confidential material before distribution.
