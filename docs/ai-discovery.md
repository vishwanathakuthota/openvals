# AI discovery with OpenVals

Use `openvals scan` to inventory local AI tools, models and project assets. Each observation tells you what OpenVals found, its state and the evidence behind it. A scan captures one moment. For ongoing worker activity, see [Agent Monitoring](agent-monitoring.md).

**Last verified with OpenVals 0.6.1** · Updated 25 December 2026

## Scan your project

Follow [Getting Started](getting-started.md) to install OpenVals. Activate the Python environment you want to inspect, open your project directory and run the following command.

```bash
openvals scan
```

To save the results as well as display them, choose a new filename.

```bash
openvals scan --project . --output inventory.json
```

Replace `.` with a directory path to inspect another project. Relative output paths start from your terminal’s working directory. OpenVals refuses to overwrite an existing report.

> **Scope and privacy** — The project path selects files and agent sessions. The scan also checks the host, visible processes, the scanner’s Python environment and the local Ollama service at `127.0.0.1:11434`. Review hardware details, asset names and filenames before sharing JSON or committing it to Git.

## Try a reproducible example

Suppose your application retrieves product documentation before answering questions. You can declare this retrieval-augmented generation (RAG) pipeline in a project manifest. This exercise needs no running model, Ollama installation or API key.

1. Create a new folder named `discovery-demo`.
2. Inside it, save the following JSON as `openvals.inventory.json`.

```json
{
  "assets": [
    {"kind": "rag", "name": "product-docs"}
  ]
}
```

3. From the **parent folder**, run the scan. Choose a different output filename if you already have an inventory report.

```bash
openvals scan --project discovery-demo --output inventory.json
```

4. Open the report and find `product-docs` under `observations`. This entry came from the verified example run.

```json
{
  "kind": "rag",
  "name": "product-docs",
  "state": "configured",
  "source": "openvals.inventory.json"
}
```

The source explains the result. OpenVals read the declaration. To confirm the pipeline serves requests or retrieves relevant documents, test the application separately.

The optional manifest accepts these asset kinds in version 0.6.1 — `agent`, `rag`, `mcp`, `model`, `vector_store`, `embedding` and `tool`. Use descriptive names and keep credentials out of the file.

## Interpret the evidence

| Finding | What you can conclude |
| --- | --- |
| Python package | A supported package is installed in the scanner’s environment. Other projects may use it. |
| Running client or runtime | A matching process was visible. It may be idle. |
| Ollama model | An installed model is available locally. A loaded model is resident in memory. Neither state confirms active generation. |
| Model weights | A GGUF or safetensors file exists in the project root or directly under `models/`. Deeper folders are outside this check. |
| Chroma database | A `chroma.sqlite3` file exists in the project root. |
| MCP server | OpenVals found a declaration in `.mcp.json`, `.cursor/mcp.json` or `.vscode/mcp.json`. It does not start the server or test connectivity. |
| Agent session | An instrumented worker wrote a snapshot. See [Agent Monitoring](agent-monitoring.md) for session details. |

## Troubleshoot missing results

Check the JSON report’s `checks` section before concluding that an asset is absent. A scan can return observations even when individual checks fail.

| Symptom | What to check |
| --- | --- |
| `missing` | An optional file may be absent. For the example, check the project path and exact manifest filename. |
| `unavailable or invalid` | Identify the affected source. Check file permissions and JSON syntax for files, or confirm that Ollama is running for model queries. |
| An installed package is missing | Confirm that OpenVals runs in the intended Python environment and that the scanner checks that package. |
| The output file already exists | Choose a fresh name such as `inventory-02.json` to keep both snapshots. |

## Inspect observations in Python

Run this from the parent folder of the demo to read the saved report without scanning again.

```python
import json
from pathlib import Path

report = json.loads(Path("inventory.json").read_text(encoding="utf-8"))
for item in report["observations"]:
    if item["source"] == "openvals.inventory.json":
        print(item["kind"], item["name"], item["state"])
```

Expected output for the demo is `rag product-docs configured`. If you chose another report filename, update the path in the script.
