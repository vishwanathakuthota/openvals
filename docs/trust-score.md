# How to read the OpenVals Trust Score

A model that answered every question with “Paris” received a **Trust Intelligence score of 0.932**. It got only one of two questions right. How can both results be true?

OpenVals reports several measures of the same evaluation. Each answers a different question. Start with the task and the consequences of a wrong answer before deciding which number matters.

## Find the right score

In the HTML report, look for the **Trust Intelligence** card near the top. This guide calls that value the Trust Score. It describes the recommended model for this run. The Python evaluator exposes separate overall and DRS values.

| Where to look | What it tells you | Verified demo |
| --- | --- | ---: |
| HTML · Trust Intelligence | Summarizes reliability, safety and factuality signals for the recommended model | 0.932 |
| Python · `drs_score` | Decision Reliability Score (DRS), used to rank completed models in the benchmark CLI. Higher ranks first. | 0.711 |
| Python · `overall_score` | Summarizes evaluation metrics using the active scoring weights | 0.795 |
| Python · `metrics["accuracy"]` | Shows how well responses matched the references under the evaluation settings | 0.500 |

**Version note** — The 0.6.1 card caption also mentions HPI. The card calculation does not directly include HPI. Review the separate hallucination results when investigating unsupported claims. The evaluator does not return a top-level `trust_score` field.

## Reproduce the example

Follow [Getting Started](getting-started.md) and activate your OpenVals environment. Use a fresh folder for the report and its charts. The scripted model needs no API key or model server. Evaluation components may download weights on first use.

Save this as `trust_demo.py`. The first two lines let Matplotlib generate charts without opening a graphical window.

```python
import matplotlib
matplotlib.use("Agg")

from openvals.benchmarking.benchmark import BenchmarkRunner
from openvals.recommendation.engine import RecommendationEngine
from openvals.reporting.html_report import generate_html_report

class FixedModel:
    def generate(self, prompt):
        return "Paris"

dataset = [
    {"prompt": "What is the capital of France?", "expected_output": "Paris"},
    {"prompt": "What is the capital of Japan?", "expected_output": "Tokyo"},
]
results = BenchmarkRunner({"demo": FixedModel()}, dataset, verbose=False).run()
report = results["demo"]
if not report["valid"]:
    raise SystemExit(report["errors"])

print("Accuracy:", report["metrics"]["accuracy"])
print("Overall:", report["overall_score"])
print("DRS:", report["drs_score"])
advice = RecommendationEngine(results).recommend(use_case="general")
generate_html_report(results, advice, output_file="trust-demo.html")
```

Run the script in that folder.

```bash
python trust_demo.py
```

The verified run printed these values.

```text
Accuracy: 0.5
Overall: 0.795
DRS: 0.711
```

Open `trust-demo.html` in a browser and locate the **Trust Intelligence** card. Keep the `charts` folder beside the HTML file when moving the report. Exact values can vary with timing, dependencies and OpenVals version.

## Investigate the gap

The response “Paris” matched the reference for France and failed for Japan. A model can repeat an incorrect answer reliably. These two geography questions also provide little evidence about safety under challenging conditions. Reading 0.932 as a 93.2% chance of a correct answer would misrepresent the evidence.

To inspect the individual answers, append this code to the script and rerun it.

```python
for sample in report["samples"]:
    print(sample["prompt"], sample["output"], sample["expected"], sample["accuracy"])
```

The only model available for recommendation was the scripted demo. Its selection tells you nothing about whether it outperforms another model. See [Benchmarking](benchmarking.md) for a comparison with a second candidate.

## Use the evidence in a release decision

Suppose a support assistant must quote the correct refund deadline. Before testing, identify the cases where a wrong deadline would block release. Include exceptions, such as different deadlines by region. If the assistant fails a required case, hold the release, record the example and rerun it after the fix. A high aggregate score cannot resolve that failure.

1. **Check completion.** Review `valid`, `status` and the sample counts. For an incomplete or invalid result, inspect `errors` and rerun before comparing scores. A missing score is different from zero.
2. **Check coverage.** Confirm that the dataset includes representative requests, difficult cases and the failures you care about. Review reference answers with a domain expert.
3. **Check comparability.** Record model identifiers, dataset revision, configuration, OpenVals version and runtime conditions. When comparing reports, confirm which model each Trust Intelligence card describes.
4. **Document the decision.** Record the acceptance criteria, failed cases, reviewer and any restrictions on use. Validate proposed thresholds against observed outcomes before relying on them.

A score alone cannot establish regulatory compliance, production safety or business impact. For more help with failed samples and individual metrics, see [Model Evaluation](model-evaluation.md).
