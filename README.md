# OpenVals — LLM evaluation, Continuous Assurance, AI asset discovery and LLM monitoring

> AI Trust Intelligence Platform for LLMs, SLMs, Private AI, and Enterprise AI Systems

**Evaluate • Benchmark • Validate • Trust Intelligence • DRS • MFS**

OpenVals is an enterprise-grade AI evaluation, validations and trust platform designed to help organizations measure, compare, validate, and deploy AI systems with confidence.

Unlike traditional AI benchmarks that focus only on accuracy, OpenVals evaluates performance, trustworthiness, factuality, reliability, safety, hallucination risk, governance readiness, and deployment confidence.

OpenVals is a Python toolkit for developers, FDE, ML engineers and researchers who need to compare language models or understand what’s running on a machine.

Use one command-line tool to **discover AI assets, watch agents work and benchmark models on the same questions**. If a provider fails halfway through a benchmark, OpenVals excludes that model from scoring. An incomplete run can’t win the comparison.

[Getting started](https://github.com/vishwanathakuthota/openvals/blob/main/docs/getting-started.md) · [Agent monitoring](https://github.com/vishwanathakuthota/openvals/blob/main/docs/agent-monitoring.md) · [AI Disovery](https://github.com/vishwanathakuthota/openvals/blob/main/docs/ai-discovery.md) · [Model Evals](https://github.com/vishwanathakuthota/openvals/blob/main/docs/model-evaluation.md) · [Benchmark](https://github.com/vishwanathakuthota/openvals/blob/main/docs/benchmarking.md) · [Trust Score](https://github.com/vishwanathakuthota/openvals/blob/main/docs/trust-score.md) · [Contribute](#contribute-to-openvals)

[![PyPI Version](https://img.shields.io/pypi/v/openvals)](https://pypi.org/project/openvals/)
[![Python](https://img.shields.io/pypi/pyversions/openvals)](https://pypi.org/project/openvals/)
[![License](https://img.shields.io/badge/license-DPCL--CE-blue)](LICENSE)
[![Downloads](https://img.shields.io/pypi/dm/openvals)](https://pypi.org/project/openvals/)
[![GitHub Stars](https://img.shields.io/github/stars/vishwanathakuthota/openvals)](https://github.com/vishwanathakuthota/openvals)

## Try OpenVals without a model or API key

Use Python 3.10 or later in a virtual environment. Install OpenVals and check the built-in finance dataset.

```bash
python -m pip install openvals
openvals validate-dataset finance
openvals scan
openvals agents
```

Look for **Status : Healthy** and **Samples: 10**. OpenVals checks for problems such as empty answers and duplicate prompts. You still need to review whether the reference answers are correct.

## What can I do next?

| I want to… | Run | What to look for |
| --- | --- | --- |
| Check my environment | `openvals doctor` | Missing dependencies, providers and setup issues |
| Inventory a local project | `openvals scan --project .` | Hardware, Ollama models, model files, MCP server settings and declared RAG pipelines |
| [Inspect MCP servers](docs/mcp-discovery.md) | `openvals mcp --project .` | Discover declarations and opt in to stdio or Streamable HTTP health and tool checks |
| [Inspect RAG pipelines](docs/rag-discovery.md) | `openvals rag --project .` | Configuration gaps, dependencies and latest retrieval checks |
| [Evaluate local documents or a sample RAG workflow](docs/rag-evaluation.md) | `openvals rag-eval --top-k 2` | Retrieval metrics, answers, configurable model reviews and local HTML, CSV and JSON reports |
| Monitor AI agents | `openvals agents --watch 1` | Activity reported by instrumented agents, refreshed every second |
| Find benchmark datasets | `openvals datasets` | Test sets for finance, healthcare, legal reasoning and software development |
| Check model providers | `openvals providers` | Provider status for Ollama, OpenAI, Anthropic and Gemini |

## Screenshots

### CLI 

<img src="./docs/images/cli.png">

### Trust Dashboard

<img src="./docs/images/dashboard.png">

### Watch an agent go from idle to busy

A project file can tell you an agent is configured. To see whether it’s working, OpenVals reads activity updates from the agent itself.

Try the [local demo](https://github.com/vishwanathakuthota/openvals/blob/main/docs/agent-monitoring.md#try-the-monitor) from a source checkout. Run `openvals agents --watch 1` in one terminal and `python examples/monitor_agent.py` in another, both from the repository root. The demo waits five seconds, works for ten seconds, then returns to idle. No model download is required.

![OpenVals terminal showing local agent activity and runtime status](https://raw.githubusercontent.com/vishwanathakuthota/openvals/main/docs/images/agents-cli.png)

### Benchmark two Ollama or forntier models

Suppose you’re choosing a model for a finance assistant. Start [Ollama](https://ollama.com/), download both models and run the same dataset against each.

```bash
openvals benchmark --dataset finance --models mistral,llama3 --report --output finance-report.html
```

Open `finance-report.html` to compare accuracy, latency and the Decision Reliability Score (DRS). Review the questions each model missed. A fast model that gets a critical calculation wrong may be a poor fit, even if it ranks first overall.

Use the built-in dataset to learn the workflow. For a deployment decision, repeat the comparison with examples from your own workload.

## Contribute to OpenVals

**Star [OpenVals on GitHub](https://github.com/vishwanathakuthota/openvals)** if it helped you evaluate a model or understand your AI environment. To build on it, [fork the repository](https://github.com/vishwanathakuthota/openvals/fork) and pick a small change you can verify.

- **Try the guide on a fresh machine.** If a step is missing, submit a documentation fix.
- **Improve discovery.** Add a test for a project configuration the scanner misses. Use fictional names and remove credentials.
- **Strengthen evaluation.** Add a regression test for a provider error or an incomplete benchmark.

From your cloned fork, install the test dependencies and run the inventory and agent tests.

```bash
python -m pip install -e ".[test]"
python -m pytest -q tests/test_inventory.py tests/test_agents.py
```

Open a pull request describing what changed and how you tested it. To [report a bug](https://github.com/vishwanathakuthota/openvals/issues/new), include your operating system, OpenVals version, command and expected result. For vulnerabilities, follow the [security policy](https://github.com/vishwanathakuthota/openvals/blob/main/SECURITY.md).

## License and project

OpenVals Community Edition uses the [Dr.Pinnacle Community Edition License](https://github.com/vishwanathakuthota/openvals/blob/main/LICENSE.md). Review the permitted uses and contribution terms before submitting changes. Commercial use requires a separate agreement.

[OpenVals](https://openvalidations.com) is a [DrPinnacle](https://www.drpinnacle.com/) initiative founded by [Vishwanath Akuthota](https://www.drpinnacle.com/vishwanath-akuthota).

**Engineering AI Trust. Measuring Enterprise Value.**

### Review RAG answers and audit evaluators

See [hybrid evaluation and unified inventory](docs/hybrid-evaluation.md) for `openvals scan`, `rag-eval --no-judge` and `judge-audit`.

[Check local vector databases](docs/vector-checks.md) with opt-in Chroma and Qdrant metadata checks.
