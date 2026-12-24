# Discover local AI models and monitor agents with OpenVals

**OpenVals 0.6.1 · User guide**

Use `openvals scan` to see what is available on your machine. Use `openvals agents` to see what your instrumented workers are doing. The first exercise takes about 20 seconds after startup and requires no model, API key or Ollama installation.

[Install](#install) · [Try the monitor](#try-the-monitor) · [Scan a project](#scan-a-project) · [Run five local models](#run-five-local-models) · [Connect your own agent](#connect-your-own-agent) · [Troubleshoot](#troubleshoot)

## Install

Use Python 3.10 or later. These commands use macOS or Linux. Start from the source checkout to get both example scripts. If you already have the 0.6.1 source, start at the virtual environment step in the repository root.

### OpenVals monitors the execution independently through its runtime instrumentation.

<img src="./images/AI-agent-runtime.png">

### OpenVals agent cli

<img src="./images/agents-cli.png">

```bash
git clone --branch v0.6.1 --depth 1 https://github.com/vishwanathakuthota/openvals.git
cd openvals
```

Create an isolated environment and install from the checkout.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
openvals version
openvals agents --help
```

Check that the version reads 0.6.1. If you installed only the Python package, you can run the CLI and SDK. The example scripts below require the source tree.

## Try the monitor

In terminal A, start the live view from the repository root.

```bash
openvals agents --watch 1
```

The number is the refresh interval in seconds. Zero sessions is normal before your first run. In terminal B, open the **same directory**, activate the same environment and start the simulation.

```bash
source .venv/bin/activate
python examples/monitor_agent.py
```

Follow the new session named **demo** in terminal A. The script simulates work by waiting. It makes no inference calls.

| Time after startup | State | Active | Done | Failed |
|---|---|---:|---:|---:|
| First 5 seconds | idle | 0 | 0 | 0 |
| Next 10 seconds | busy | 1 | 0 | 0 |
| Final 5 seconds | idle | 0 | 1 | 0 |
| After exit | stopped | 0 | 1 | 0 |

Press Ctrl+C in terminal A to stop watching. This leaves the worker alone. Run `openvals agents` for a single snapshot.

### Read a session

Each start creates a new session ID. Two rows with the same name can be different runs. Stopped sessions remain in the list.

| Field | Meaning |
|---|---|
| active / done / failed | In-flight, successful and unsuccessful monitored calls in this session. An exception, cancellation or early stream close can count as a failure. |
| age | Seconds since the worker last wrote its snapshot. The default heartbeat is 15 seconds. The watcher can refresh faster than the worker. |
| RSS | Resident memory of the Python process in bytes. |
| CPU | Cumulative CPU seconds for that process, including earlier work. |
| invalid | Session files the reader could not interpret. Valid rows still appear. |

An **idle** worker has no active tasks. A **busy** worker has at least one. A **stopped** worker closed its monitor. A **stale** session has gone more than 120 seconds without an update or a clean stop. Treat its last task counts as historical.

Workers in one Python process share CPU and memory readings. Do not add those values across sessions. Ollama runs separately. Use `ollama ps` to inspect loaded models.

## Scan a project

```bash
openvals scan
openvals scan --project . --output inventory.json
```

The second command also saves JSON. Choose a new filename each time. The CLI refuses to overwrite an existing report. To inspect another project, pass its directory to both `openvals scan --project PATH` and `openvals agents --project PATH`.

## Review the generated results

```bash
.openvals(your-project-name)/
├── agents/
│   └── Agent session snapshots
└── demos/
    └── trial-xxxxxxxx.jsonl
```

## Review the results using

```bash
cat .openvals/demos/*.jsonl
```

| Observation | How to interpret it |
|---|---|
| Hardware | Host CPU, memory and acceleration diagnostics. Free disk refers to the current working directory. |
| Installed package | The package is available in the scanner's Python environment. |
| Running client or runtime | A matching process name was visible. It may be idle. |
| Installed / loaded model | Ollama lists the model locally or reports it resident. Neither state proves active generation. |
| Weight file | A GGUF or safetensors file was found in the project root or its models directory. |
| MCP configured / disabled | A declaration was found in .mcp.json, .cursor/mcp.json or .vscode/mcp.json. The scanner does not start the server or test connectivity. |
| AgentMonitor | A worker wrote a session snapshot. Only instrumented workers provide these task counts. |

The optional `openvals.inventory.json` file can declare additional assets. For example, place this file in the scanned directory to record a known RAG pipeline.

```json
{"assets":[{"kind":"rag","name":"product-docs"}]}
```

This example reports **configured**. A declaration alone cannot prove that a pipeline is serving requests. Manifest entries and monitored sessions appear separately. Missing optional files are normal.

For Python applications, use the same scanner directly.

```python
from openvals.diagnostics.inventory import scan

snapshot = scan(project=".")
for item in snapshot["observations"]:
    print(item["kind"], item["name"], item["state"])
```

## Run five local models

This exercise makes real requests to [Ollama](https://ollama.com/) on the same machine at 127.0.0.1 port 11434. Start Ollama and run `ollama list`. Download only missing models. Downloads require network access and substantial disk space.

```bash
ollama pull llama3
ollama pull mistral
ollama pull deepseek-r1
ollama pull qwen3:4b
ollama pull llama2
```

Start `openvals agents --watch 1` in terminal A. In terminal B, from the same repository root with the environment activated, run the following command.

```bash
python examples/openvals_local_agents.py
```

The script checks all five model names before starting. Each role receives a synthetic customer support scenario and excerpts from earlier answers. Requests run sequentially. The script asks Ollama to unload each model after its response, which can affect other local users of the model.

| Order | Worker | Model | What to check |
|---|---|---|---|
| 1 | research | llama3:latest | Are coverage and accuracy calculated separately? |
| 2 | validation | mistral:latest | Does the reviewer notice the supplied counts? |
| 3 | reasoning | deepseek-r1:latest | Is the proposed release condition measurable? |
| 4 | classification | qwen3:4b | Is the decision HOLD, LIMITED TRIAL or EXPAND? |
| 5 | summary | llama2:latest | Does the final recommendation preserve the numbers and decision? |

A successful run ends with five stopped sessions, each with one completed task. The terminal prints the path to a JSON Lines report. A failed request stops the sequence, so a partial report may contain fewer than five rows.

### Inspect the latest report

Run this from the same directory after the demo.

```bash
python - <<'PY'
import json
from pathlib import Path

files = sorted(Path(".openvals/demos").glob("trial-*.jsonl"))
if not files:
    raise SystemExit("No demo report found in this directory.")
print(files[-1])
for line in files[-1].read_text(encoding="utf8").splitlines():
    row = json.loads(line)
    print(row["role"], row["model"], row["status"], row["seconds"], "seconds")
    print(row.get("answer") or row.get("error"))
PY
```

**Check the answers independently.** The assistant answered 80 of 100 tickets, giving 80% coverage. Reviewers accepted 68 of the 80 answers, giving 85% accuracy among answered tickets. Two of the 12 wrong answers exposed private information, or 16.67% of incorrect answers.

In one local run, all five calls completed. The classifier recommended HOLD, but the summary recommended a limited trial and described 80% as correctness. A human found these discrepancies by reviewing the report. The monitor records execution outcomes and does not grade factual accuracy. Your answers and timing may differ.

## Connect your own agent

Run this standalone example in the same project as the watcher. Replace the example function with your existing request handler. Keep the outer context open for the worker lifetime and the inner context around each request.

```python
from openvals.diagnostics.agents import AgentMonitor

def handle_request(text):
    return text.upper()

with AgentMonitor("support", project=".") as worker:
    for request in ["first", "second"]:
        with worker.task():
            result = handle_request(request)
            print(result)
```

For an existing LangChain runnable or compiled LangGraph graph, pass your own graph and state to this helper.

```python
from openvals.diagnostics.agent_adapters import MonitoredAgent

def run_graph(graph, state):
    with MonitoredAgent(graph, "support") as agent:
        return agent.invoke(state)
```

For an existing CrewAI crew, the adapter dispatches to kickoff.

```python
from openvals.diagnostics.agent_adapters import MonitoredAgent

def run_crew(crew):
    with MonitoredAgent(crew, "research") as agent:
        return agent.invoke(inputs={"topic": "service quality"})
```

Install your chosen framework separately. Use `await agent.ainvoke(...)` inside an async function when the target supports asynchronous execution. For graph streams, consume the iterator inside the context and close it if you stop early. Each wrapped invocation counts once. Internal nodes and calls made outside the wrapper are invisible.

LangChain was tested locally. The LangGraph and CrewAI interfaces were tested with stand-ins. Verify compatibility with your installed framework before deployment.

## Protect local data

Use a trusted, writable project directory. Session snapshots in `.openvals/agents/` contain worker names, process IDs and counters. The five-model demo separately saves scenario text, instructions, output and errors in `.openvals/demos/`. Keep the synthetic example for your first run.

Before committing project changes, check that your .gitignore includes both directories. Review exported inventory files separately before sharing them.

```gitignore
.openvals/agents/
.openvals/demos/
```

## Troubleshoot

| Symptom | What to do |
|---|---|
| No such command agents | Activate the environment used for installation. Check `command -v openvals` and `openvals version`. Reinstall from the 0.6.1 checkout. |
| No sessions while a worker runs | Check both terminals with `pwd`. Match the monitor's project directory and confirm the worker uses the wrapper. |
| A session stays stale | Check whether the worker exited abruptly, lost write access or stopped updating. Restarting creates a new ID. |
| Missing MCP files | Ignore these lines if you do not use project MCP configuration. Global client configuration may be elsewhere. |
| Ollama unavailable or a model is missing | Start Ollama, run `ollama list` and compare exact names with the table. The demo expects the default local port. |
| Incomplete response or timeout | Check the last report row and available memory. Stop unrelated workloads and rerun. Each request has a 300-second socket timeout. |
| Report already exists | Supply a fresh output path with `-o`. |

[OpenVals source and issues](https://github.com/vishwanathakuthota/openvals)
