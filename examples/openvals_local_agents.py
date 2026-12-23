"""Run from the OpenVals repository with python3 examples/openvals_local_agents.py."""
import http.client
import json
import re
import sys
import time
from contextlib import ExitStack
from pathlib import Path

from openvals.diagnostics.agents import AgentMonitor

CASE = """Synthetic support trial. Of 100 tickets, an assistant answered 80.
Reviewers marked 68 of those answers correct. Of the 12 wrong answers,
two exposed private customer information. No baseline, costs or response
times were recorded. Should the company expand deployment?"""
TEAM = [
    ("research", "llama3:latest", "Calculate coverage and accuracy among answered tickets. Show denominators."),
    ("validation", "mistral:latest", "Check the previous calculations against the case. Correct mistakes and flag missing evidence."),
    ("reasoning", "deepseek-r1:latest", "Explain the most important operational risk and propose a measurable release condition."),
    ("classification", "qwen3:4b", "Choose HOLD, LIMITED TRIAL or EXPAND. Give a single reason."),
    ("summary", "llama2:latest", "Write a three-sentence executive recommendation with the verified numbers, privacy risk and next action.")
]


def api(path, payload=None):
    conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=300)
    try:
        conn.request("GET" if payload is None else "POST", "/api/" + path,
                     None if payload is None else json.dumps(payload),
                     {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Ollama HTTP {response.status}: {response.read(500).decode(errors='replace')}")
        return json.loads(response.read())
    finally:
        conn.close()


def run():
    available = {m["name"] for m in api("tags")["models"]}
    missing = [m for _, m, _ in TEAM if m not in available]
    if missing:
        raise RuntimeError("Missing local models: " + ", ".join(missing))
    folder = Path(".openvals") / "demos"
    folder.mkdir(parents=True, exist_ok=True)
    output = folder / f"trial-{time.time_ns()}.jsonl"
    history = ""
    print(CASE, "\nReport:", output, flush=True)
    with ExitStack() as stack, output.open("x", encoding="utf8") as report:
        agents = {role: stack.enter_context(AgentMonitor(role)) for role, _, _ in TEAM}
        for role, model, instruction in TEAM:
            print(f"\n{role.upper()} | {model} | running", flush=True)
            start = time.monotonic()
            row = dict(role=role, model=model, case=CASE, instruction=instruction)
            try:
                with agents[role].task():
                    payload = dict(model=model, stream=False, keep_alive=0,
                                   prompt=f"Case: {CASE}\nPrior drafts (may be wrong): {history}\nTask: {instruction} Use only the case. Under 80 words.",
                                   options=dict(temperature=0, num_ctx=4096, num_predict=1024))
                    if model.startswith("qwen3"):
                        payload["think"] = False
                    result = api("generate", payload)
                    answer = re.sub(r"<think>.*?</think>", "", result["response"], flags=re.S).strip()
                    if not result.get("done") or result.get("done_reason") == "length" or not answer or "<think>" in answer:
                        raise RuntimeError(f"{model} did not finish a usable answer")
                    row.update(answer=answer, tokens=result.get("eval_count"), status="completed")
                    history += f"\n{role}: {answer[:900]}"
            except Exception as exc:
                row.update(status="failed", error=str(exc))
                raise
            finally:
                row["seconds"] = round(time.monotonic() - start, 2)
                print(json.dumps(row, ensure_ascii=False), file=report, flush=True)
            print(answer, f"\nElapsed {row['seconds']}s", flush=True)
    print("\nFive calls completed. Review the answers before relying on them.")


if __name__ == "__main__":
    try:
        run()
    except (OSError, RuntimeError, ValueError, KeyError, http.client.HTTPException) as exc:
        sys.exit(f"Stopped: {exc}. Check that Ollama is running and run ollama list.")
