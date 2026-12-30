# Review RAG answers and measure judge reliability

Run from the project directory with the existing [RAG setup](rag-evaluation.md).
Use a new run directory for each experiment.

```sh
openvals rag-eval --no-judge
openvals rag-eval --judge mistral
openvals rag-eval --judge mistral --judge deepseek-r1
python3 examples/judge_audit.py
```

Add --cpu on a supported Mac if needed. The first command still uses embedding
and generation models. All modes measure retrieval, refusal behavior, normalized
exact match and multiset token F1. The last two evaluation commands add independent
votes per criterion. Default judges remain unchanged. The Python demo uses synthetic
votes and labels, including one false acceptance.

The lexical checks compare case-folded word tokens and discard punctuation.
Paraphrases can score poorly and punctuation-sensitive answers can match incorrectly.
The review queue includes nonmatches, incorrect refusals or missed refusals,
judge disagreements, failed criteria and control conflicts. A flag requests review.
Never treat the queue length as the number of incorrect answers.

## Independent review

Use the printed run directory. Give reviewers blind-review.json and
labels.template.json without the model votes. Keep sensitive evidence local.
Save a copy of the template as labels.json and replace each null with true or false.
For each answer judge faithful (no contradiction), relevant (directly resolves
the question) and grounded (explicit evidence for every factual claim).
Accept UNKNOWN on all three only if evidence is insufficient. Resolve differences
between reviewers before auditing.

```sh
openvals judge-audit --report report.json --labels labels.json
```

Run this inside the run directory. The audit compares the first report to
human labels per judge and criterion. False acceptance uses human negatives,
false rejection uses human positives. Agreement is the fraction matching labels.
Cohen's kappa adjusts for chance. Undefined values are null.
Repeat --report with independently generated reports to measure the fraction of
cases where all votes agree across runs. Only identical case sets, answers,
retrieved evidence, roles and model versions are comparable. Do not reuse a
report as a second trial. Changed answers require separate review. Reports
created before this feature lack case IDs. Boolean votes cannot establish
probability calibration. Use representative held-out cases before drawing conclusions.

## Unified inventory

```sh
openvals scan --project . --output snapshot.json
openvals scan --project . --include-ips
```

The default project is the working directory. The scanner reads project MCP files
(.mcp.json, .cursor/mcp.json and .vscode/mcp.json), agent sessions, RAG declarations
and artifacts. It queries local Ollama for stored size and parameter labels when
available. File size is not runtime memory. Local non-loopback addresses are opt-in.
Review snapshots before sharing.

A rag_run is historical evidence in rag-runs/<32 lowercase hex digits>/openvals.rag.json
(first 100 directory entries only). Pass that run directory as --project for details.
A complete pipeline configuration does not establish a live database connection.
Database process names and dbt_project.yml, airflow.cfg and prefect.yaml are hints.
For explicit declarations put this in openvals.inventory.json, merging existing assets.

```json
{"assets":[{"kind":"model_provider","name":"local-models"},{"kind":"inference_provider","name":"ollama"},{"kind":"database","name":"warehouse"},{"kind":"database_pipeline","name":"orders"},{"kind":"etl_scheduler","name":"airflow"},{"kind":"etl_pipeline","name":"nightly"},{"kind":"integration","name":"crm"}]}
```

Use nonsecret names. The scanner does not crawl the entire disk, enumerate cloud
accounts, execute project code or probe external hosts. A previous HTTP MCP check
does not register a server. Zero observations describe the selected scope only.
Live vector database connectivity is a separate milestone.

## Probability calibration

For numeric probabilities supplied independently by an evaluator, add --probabilities probabilities.json to judge-audit. Use one entry per case ID from the first report. Include every judge and criterion. Example shape for a single judge:

```json
{"CASE_ID":{"mistral":{"faithful":0.9,"relevant":0.8,"grounded":0.6}}}
```

Values must be numeric probabilities in [0,1] of a positive human label, collected before seeing human decisions. Boolean votes alone do not supply these probabilities. Keep probability files private. The Brier score is the mean squared error. Expected calibration error (ECE) weights absolute differences between mean probabilities and observed positive rates by bin frequency. Bins 0–9 span tenths, with 1 included in bin 9. Inspect bin counts and evaluate on held-out labels. The command measures calibration and does not train a calibrator.
