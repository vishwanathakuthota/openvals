# MCP discovery, health checks and tool inventory

OpenVals 0.6.2 adds a dedicated MCP command. Install from the updated repository with `python3 -m pip install .` and confirm `openvals version`. No additional MCP package is required.

## Find project servers without launching them

```bash
openvals mcp --project .
openvals mcp --project . -o declarations.json
```

The JSON lists names, source files, configured or disabled state and transport hints. A URL is a hint only. Each declaration stays separate. No project command runs and no URL is contacted. Check the per-file status, including partial (some entries skipped), missing and unreadable or invalid. Use a new output filename each time.

## Check a trusted local server

From the repository root run this example in a macOS or Linux shell.

```bash
openvals mcp --stdio '["python3","examples/mcp_demo.py"]'
```

Expect responsive health, complete inventory and two names, ticket_count and ticket_status. This included demonstration server advertises tools on separate pages. It has no business data or executable tool implementations.

To monitor repeated cold starts every 30 seconds after each check, use the following command. Stop with Ctrl+C.

```bash
openvals mcp --stdio '["python3","examples/mcp_demo.py"]' --timeout 10 --watch 30
```

For a single report replace --watch 30 with -o health.json. To check your own server replace the array with its trusted executable and arguments. Use absolute paths or run from the correct working directory. The project option only affects passive discovery.

**Only run commands you trust.** This starts a real child process with your permissions and inherited environment. Startup itself can have side effects. Keep secrets out of command arguments. Never paste an unreviewed configuration into --stdio. The client launches a new process for each probe and terminates it afterward. It never sends tools/call.
## How the architecture works
<img src="./images/MCP-discovery.png">

## MCP Usage
<img src="./images/mcp-cli.png>

| Field | Interpretation |
|---|---|
| health | responsive means initialization and ping succeeded. unverified means the probe could not establish responsiveness. |
| ping_ms | Time for one protocol ping, excluding startup and tool listing. |
| inventory | complete includes all retrieved pages. unsupported means no tools capability. unknown means no reliable list. |
| tools | Unique sorted names. An empty array is a successful empty list. null means no verified inventory. |
| stage and error | Inspect launch, initialize, ping or tools/list to locate failures. An error in a single probe exits with code 1. |

If launch fails check the executable path. For initialization errors ensure the server uses newline-delimited JSON-RPC on stdout and logs only to stderr. Timeout covers the exchange after launch. Raise it up to 120 seconds for slow starts. Tool listings are capped at 20 pages and 1 MiB per line. Repeated cursors or unsupported names invalidate the inventory. A successful ping cannot establish tool correctness or permission to use a tool.

## Check an authorized Streamable HTTP endpoint

Use an endpoint you trust and have permission to monitor. For example, to check the public Microsoft Learn documentation endpoint once, run either command.

```bash
openvals mcp --http https://learn.microsoft.com/api/mcp --timeout 30
python3 examples/mcp_http_demo.py https://learn.microsoft.com/api/mcp
```

For your own HTTPS server set MCP_URL to its exact endpoint and provision MCP_ACCESS_TOKEN through your secret manager. Pass the environment variable name only. Do not send credentials to the public example.

```bash
openvals mcp --http "$MCP_URL" --token-env MCP_ACCESS_TOKEN --timeout 30 -o access.json
openvals mcp --http "$MCP_URL" --token-env MCP_ACCESS_TOKEN --watch 60
```

Each check opens a fresh session, negotiates a protocol version, sends the initialized notification, pings and lists advertised tools. Session cleanup attempts DELETE only for the newly issued session. A server can decline session deletion. Check the cleanup status separately. Stop polling with Ctrl+C.

Read access by method. Accepted means that operation succeeded with the supplied request. A 401 indicates authentication is needed or the credential was rejected. A 403 indicates refusal, which can include origin policy. Check insufficient_scope for an explicit challenge. A successful ping with a refused tools/list means the server responded but the inventory remains unknown. The client never calls tools. Tool visibility alone cannot establish permission to execute a tool. Tokens are supplied by the operator. No OAuth login, refresh, role inference or permission escalation is performed.

HTTPS is required except unauthenticated numeric loopback HTTP. Redirects, embedded credentials, query parameters and fragments are unsupported. This implementation accepts JSON and SSE responses to POST, with a 1 MiB response limit. It does not support legacy HTTP+SSE, unsolicited server requests, stream resumption. HTTPX honors environment proxy and CA settings. Use a trusted network configuration. Use dedicated low-privilege credentials. Protect reports because names may expose internal details.

## Use the broader inventory scanner
OpenVals reads configuration files without starting MCP servers, connecting to their URLs or listing their tools. A **configured** entry can point to a server that does not exist. The example below demonstrates that distinction.

## Scan an existing project

Follow [Getting Started](getting-started.md) and activate your OpenVals environment. From the project root, run the following command.

```bash
openvals scan --project .
```

Look for rows whose asset type is `mcp`. The source in parentheses identifies the file to review. OpenVals checks these paths relative to the directory you select.

| File | Top-level JSON key |
| --- | --- |
| `.mcp.json` | `mcpServers` |
| `.cursor/mcp.json` | `mcpServers` |
| `.vscode/mcp.json` | `servers` |

The scanner does not recursively search subprojects or automatically read user-wide editor settings. For a nested project, point `--project` directly at its root.

## Try two example servers

Create a fresh folder named `mcp-demo`. Save the following as `.mcp.json` inside it. The placeholder URLs require no credentials or live services.

```json
{
  "mcpServers": {
    "product-docs": {"url": "https://docs.example.invalid/mcp"},
    "legacy-docs": {"url": "https://legacy.example.invalid/mcp", "disabled": true}
  }
}
```

From the **parent** of `mcp-demo`, run the following command.

```bash
openvals scan --project mcp-demo --output mcp-report.json
```

The verified run included these two rows among the wider inventory results.

```text
mcp               configured     product-docs  (.mcp.json)
mcp               disabled       legacy-docs  (.mcp.json)
```

- **configured** means OpenVals found a server object without a Boolean `"disabled": true` flag. An empty object can qualify. OpenVals does not validate the transport or confirm the client enabled the server.
- **disabled** means the declaration explicitly contains `"disabled": true`. This describes that file only. A string such as `"true"` does not trigger this state.

If you run the example again, choose a new output filename. OpenVals refuses to overwrite an existing report.

## Read only the MCP entries

Save this script beside `mcp-report.json` as `read_mcp.py` and run `python read_mcp.py` from that folder.

```python
import json
from pathlib import Path

report = json.loads(Path("mcp-report.json").read_text(encoding="utf-8"))
for item in report["observations"]:
    if item["kind"] == "mcp":
        print(item["name"], item["state"], item["source"])

for path in (".mcp.json", ".cursor/mcp.json", ".vscode/mcp.json"):
    print(path, report["checks"][path])
```

The optional `openvals.inventory.json` manifest can also declare MCP assets. Check `source` to distinguish a manually recorded asset from an editor configuration. A Python package named `mcp` alone does not establish that a server is configured.

## Resolve conflicting or missing results

In a second test, the same name appeared in two files. OpenVals retained both observations.

| Name | State | Source |
| --- | --- | --- |
| catalog | configured | `.cursor/mcp.json` |
| catalog | disabled | `.vscode/mcp.json` |

Review the file used by the client you intend to run. OpenVals does not choose a winner or merge these declarations.

| Check result | What to do |
| --- | --- |
| `ok` but an entry is absent | Confirm that the server value is a JSON object. The scanner skips individual entries such as `"catalog": false`. |
| `missing` | Optional files can be absent. Check the selected root, hidden filename and extension. OpenVals skips symbolic links to configuration files. |
| `unavailable or invalid` | Check read permissions, JSON syntax, the required top-level key and its object value. Files larger than 1 MiB exceed the reader limit. |

A malformed file can coexist with valid observations from other files. Review all three checks before concluding that the project has no MCP declarations.

## Before sharing a report

The JSON export includes the broader [AI Discovery](ai-discovery.md) inventory, including host details and other asset names. Review it before sharing. For an MCP-only discussion, share the relevant names, states and sources after checking for sensitive identifiers. Keep credentials and raw configuration files private.
