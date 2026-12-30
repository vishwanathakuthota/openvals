# Evaluate RAG with your own documents

Install the Community RAG extra with `python3 -m pip install "openvals[rag]==0.6.3"` or use `python3 -m pip install ".[rag,test]"` from source. Python 3.12 is recommended. Use `openvals rag` for inventory and `openvals rag-eval` for evaluation.

## Quick start with custom passages

The source checkout includes [two passages and three reference questions](../examples/rag_custom). Start Ollama and download nomic-embed-text, llama3 and mistral as described below. From the repository root run:

```bash
openvals rag-eval --documents examples/rag_custom/docs --dataset examples/rag_custom/questions.json --embedding nomic-embed-text --model llama3 --judge mistral --top-k 1 --check

openvals rag-eval --documents examples/rag_custom/docs --dataset examples/rag_custom/questions.json --embedding nomic-embed-text --model llama3 --judge mistral --top-k 1 --output rag-runs
```

On a supported Mac, append `--cpu` to both commands for the CPU fallback. Append `--json` for a machine-readable summary instead of a table. Progress goes to stderr. Repeat `--judge` for multiple reviewers. Omitting it selects Mistral and DeepSeek R1. Use simple local model names with optional tags. Choose an embedding model compatible with Nomic search prefixes and judges that support structured JSON.

Use a directory containing one short UTF-8 .txt or .md passage per file. No recursive loading. Filenames without extensions are unique case-sensitive IDs of 1–64 letters (ASCII), digits, underscores or hyphens. Split long documents yourself. Each passage is limited to 2,000 characters. Set top-k between 1 and the smaller of 100 and the passage count. The default is 2.

Supply a JSON array of unique questions up to 500 characters long. For example, with travel.txt and training.md:

```json
[
  {"question":"When are travel claims due?","expected":["travel"],"reference":"Within 14 days"},
  {"question":"What is the parking allowance?","expected":[],"reference":"UNKNOWN"}
]
```

List every relevant passage ID. Use an empty list and UNKNOWN only when the corpus lacks an answer. Verify the references yourself. The engine constructs a temporary Chroma collection from your passages. It does not interrogate an existing production index. Input and model text is recorded in the reports. Use approved data and trusted local models, keep output private, and avoid cloud-backed Ollama aliases.

The readiness check verifies input structure, identifiers, k, the Chroma import, local model tags and CPU prerequisites without inference. It cannot guarantee model compatibility, memory availability or answer quality.

## Interpret abstentions

A refusal must be UNKNOWN, ignoring surrounding whitespace, capitalization and one optional final period. Each row records correct_refusal, missed_refusal, false_refusal or answered. Answered does not imply factually correct. Control conflicts flag a missing-answer case where at least one reviewer dimension differs from the expected binary refusal outcome. Review the original votes and retrieved text. Flags never overwrite model judgments. A single reviewer gives N/A for disagreement. With no controls the abstention summary is N/A. With only controls the retrieval averages are N/A.

The scan snapshot tracks the first reference ID of the first answerable question, if any. It is separate from the aggregate report. The table below describes the built-in exercise.

## Built-in policy exercise

OpenVals 0.6.3 includes a six-question synthetic experiment. Five questions have reference answers. One asks about parking reimbursement, which the policies never mention. The correct response to that question is UNKNOWN.

## Set up

Use a Python 3.12 development environment. Install from the updated checkout. Start Ollama at 127.0.0.1 port 11434. Only pull models missing from ollama list. The downloads can consume multiple gigabytes.

```bash
python3 -m pip install ".[test]" "chromadb==0.6.3"
ollama list
ollama pull nomic-embed-text
ollama pull llama3
ollama pull mistral
ollama pull deepseek-r1
openvals rag-eval --top-k 2 --output rag-runs
```

The default command uses Ollama's local embed and generate APIs. It requests unloading after the last call to each model. Avoid concurrent workloads on the same server. No paid API is needed.

On macOS with the Ollama application installed in Applications, use this fallback if Metal fails to initialize.

```bash
openvals rag-eval --cpu --top-k 2 --output rag-runs
```

CPU mode still reads the local Ollama tags API. It uses the application's bundled llama-server binary with CPU-only settings and default GGUF files under ~/.ollama/models. It starts short-lived loopback processes, one model at a time. This option depends on the installed application's internal layout. It was tested on one Mac. Generation can differ between backends.

## Inspect a run

Each invocation prints an absolute directory. Use that same directory in every terminal. Open report.html in a browser and expand the evidence for each question. report.csv contains one row per case. report.json includes model digests, policy text, settings, judgments and summary. progress.json is intermediate data. A run without final reports is incomplete.

Use `openvals rag --project "/absolute/run/directory"` to inspect the configuration and a separate travel query check. The snapshot expires after 120 seconds. It is not the aggregate benchmark. The in-memory Chroma collection is discarded after retrieval.

## How to interpret the numbers

Nomic embeds six short records, one chunk per policy, and six questions. Chroma returns k distinct records by cosine distance. The allowed k range is 1–6. Reference document IDs are defined in openvals/diagnostics/rag_eval.py. Reference answers are for human review and are withheld from the generator and judges.

| Report key | Meaning |
|---|---|
| precision | Mean relevant results divided by k |
| recall | Mean fraction of reference records retrieved |
| rr | Mean reciprocal rank of the first relevant result, zero on misses |
| ndcg | Mean binary discounted gain divided by ideal gain at k, with rank weight 1/log2(rank+1) |
| retrieval_ms | Mean Chroma lookup time excluding embedding |
| generation_ms | Mean Llama 3 call time including any cold start |
| disputed_cases | Number of answers on which reviewers differ in at least one dimension |

Retrieval scores exclude the parking control. Its row has null retrieval scores. Latency and model review summaries cover all six questions. At k=2, four questions have a single relevant policy and one has two, so the best possible mean precision is 0.60. A perfect recall score alone cannot establish answer correctness.

Llama 3 answers from the retrieved records. Mistral and DeepSeek R1 separately judge contradiction avoidance (faithful), directness (relevant) and explicit evidence for all factual claims (grounded). Values are fractions of positive votes per reviewer. An appropriate refusal is allowed. The parking control also has an exact abstention check, ignoring case and a trailing period. These are model opinions on a small fixed dataset. Check disagreements and references manually before drawing conclusions. No production quality threshold is implied.

The CPU fallback disables extended reasoning for DeepSeek R1 to keep the structured classification within its token budget. The default backend requests think=false for that model. Both reviewers use the same short rubric and are not calibrated against human labels. Reviewers can misclassify an appropriate refusal. A failed or truncated generation stops the run rather than producing a partial score.
