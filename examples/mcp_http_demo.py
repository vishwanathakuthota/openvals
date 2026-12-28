"""Run with an explicit trusted Streamable HTTP endpoint."""
import argparse
import asyncio
import json

from openvals.diagnostics.mcp_http import monitor

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("--token-env")
    args = parser.parse_args()
    result = asyncio.run(monitor(args.url, args.token_env, timeout=30))
    print(json.dumps(result, indent=2))
    raise SystemExit(int("error" in result))
