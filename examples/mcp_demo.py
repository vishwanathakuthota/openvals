"""Local MCP demo. Advertises two tools over two pages without executing them."""
import json
import sys

for line in sys.stdin:
    msg = json.loads(line)
    if "id" not in msg:
        continue
    method = msg["method"]
    response = dict(jsonrpc="2.0", id=msg["id"])
    if method == "initialize":
        response["result"] = dict(protocolVersion=msg["params"]["protocolVersion"],
            capabilities={"tools": {}}, serverInfo=dict(name="demo", version="1"))
    elif method == "ping":
        response["result"] = {}
    elif method == "tools/list":
        first = "cursor" not in msg["params"]
        tool = dict(name="ticket_count" if first else "ticket_status", inputSchema={"type":"object"})
        response["result"] = {"tools": [tool]}
        if first:
            response["result"]["nextCursor"] = "second"
    else:
        response["error"] = dict(code=-32601, message="Unsupported")
    print(json.dumps(response), flush=True)
