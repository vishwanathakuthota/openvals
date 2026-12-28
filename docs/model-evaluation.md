# Model evaluation with OpenVals

Can a model be consistent and still give the wrong answer? Evaluate a model that always says “Paris” to see how a successful run can reveal a failed answer.

## Run the example

Follow [Getting Started](getting-started.md) and activate the Python environment containing OpenVals. This fixed-response demo requires no API key or running model server. Evaluation components may download weights on first use.

Save the following as `evaluate_demo.py`.

```python
from openvals.core.evaluator import Evaluator

dataset = [
    {"prompt": "What is the capital of France?", "expected_output": "Paris"},
    {"prompt": "What is the capital of Japan?", "expected_output": "Tokyo"},
]

class DemoModel:
    def generate(self, prompt):
        return "Paris"  # Deliberately wrong for Japan

model = DemoModel()
result = Evaluator(model=model, dataset=dataset).run()
print(result["status"], result["successful_samples"], "/", result["total_samples"])
if not result["valid"]:
    print(result["errors"])
    raise SystemExit(1)

for row in result["samples"]:
    print(row["output"], "vs", row["expected"], "| accuracy", row["accuracy"])
```

Run it from the same directory.

```bash
python evaluate_demo.py
```

Verified output after startup

```text
completed 2 / 2
Paris vs Paris | accuracy 1.0
Paris vs Tokyo | accuracy 0.0
```

## Read the results

Both samples completed. Only one answer was correct. Append these lines to inspect the summary and the second response.

```python
print(result["metrics"])
print(result["overall_score"], result["drs_score"])
print(result["samples"][1])
```

| Metric | Observed value | Interpretation |
| --- | ---: | --- |
| accuracy | 0.5 | One answer matched its reference. |
| consistency | 1.0 | The model repeated its answer even when it was wrong. |
| semantic | 0.746 | Average similarity exceeded accuracy. Related city names can still refer to different places. |

The report also includes latency, reliability, safety, variance, hallucination and factuality. Inspect each sample’s `factual_analysis` and `hallucination_analysis` alongside the actual response. Check claims against reliable references.

Use the overall and DRS scores to summarize this dataset. Two questions only demonstrate the workflow. For production decisions, test representative tasks and define which errors would block release. Demo latency measures a Python function returning fixed text.

## Handle failed runs

Check `valid` before interpreting scores. These three cases were tested with the demo model.

| Input | Status | Next step |
| --- | --- | --- |
| Both original questions | `completed` | Review individual answers and aggregate metrics. |
| Both questions plus an empty prompt | `incomplete` | Inspect `errors`, fix the failed record and rerun the full dataset. |
| Empty dataset | `invalid` | Supply at least one usable sample. |

For incomplete or invalid runs, `overall_score`, `drs_score` and `metrics` are `None`. Keep missing scores separate from zero. Runs can also be invalid if every sample fails or scoring fails.

To reproduce the incomplete run, insert this line immediately before the line beginning with `result = Evaluator`.

```python
dataset.append({"prompt": ""})
```

The script prints the errors and exits with code 1. Index 2 identifies the third record because indexing begins at zero. Remove the added line before continuing.

## Evaluate your own model

Replace `model = DemoModel()` with an object whose `generate(prompt)` method returns nonempty text. Raise an exception if a request fails. OpenVals 0.6.1 also rejects responses beginning with `ERROR`, regardless of case.

For a local Ollama server, run `ollama list` and substitute an installed model name for `llama3` in this optional example.

```python
from openvals.models.ollama_model import OllamaModel

model = OllamaModel(model="llama3")
```

The verified results above use the fixed demo. Live answers and timing will vary. Reliability and consistency checks may call your model multiple times per prompt. Start small to estimate runtime and provider costs.

Give each record a nonempty `prompt` and a reviewed `expected_output`. Record the model version, settings and dataset revision. Keep these fixed across runs except for the change you want to measure.

## Troubleshooting

- **Missing response** — Check `result["errors"]` for the sample index and provider error. Verify the server and model name.
- **Slow first run** — Allow time for evaluation components to load. Check network access if a required download fails.
- **Unexpectedly low accuracy** — Review alternate valid answers and ambiguous wording before changing a reference.
- **Sharing results** — Check prompts, outputs, references and errors for confidential information before exporting them.

