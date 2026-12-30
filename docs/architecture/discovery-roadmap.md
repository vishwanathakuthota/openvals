# OpenVals discovery tracker

| Phase | Status | Acceptance criterion |
|---|---|---|
| 1C.03 Inventory | Released in 0.6.0 | Local scan and JSON report |
| 1C.04 Agent activity | Local implementation | Observe idle, busy, stale and stopped workers plus task outcomes |
| 1C.04 Framework adapters | Implemented, partial verification | Verify task lifecycle against a real LangGraph worker including cancellation |
| 1C.05 MCP | Local stdio and Streamable HTTP implemented | Distinguish configured servers from responding servers and list available tools |
| 1C.06 RAG | Local discovery, retrieval checks and synthetic end-to-end evaluation | Link retriever, embedding model and store with evidence |
| 1C.07 Registry | Planned | Compare snapshots and track ownership and changes |
| 1C.08 Infrastructure | Planned | Import authorized container and cloud inventories |
| 1C.09 Shadow AI | Planned | Compare detected assets against an approval registry |
| 1C.10 Governance | Planned | Link inventory records to evaluation and governance evidence |

## Try the monitor

From an editable installation run this in one terminal and
`openvals agents --watch 2` in another from the same directory.
Use Ctrl+C to stop watching. Run `openvals scan` for the combined inventory.

```python
import time
from openvals.diagnostics.agents import AgentMonitor

with AgentMonitor("support") as worker:
    time.sleep(5)
    with worker.task():
        time.sleep(10)
    time.sleep(5)
```

Expect idle, busy, idle and stopped. Wrap the actual request handler in
worker.task() and keep the outer context alive until all work has ended.
Create one monitor per worker after process startup. Use project= to specify
the directory shared with the CLI. The agent needs write access there.

Snapshots in .openvals/agents are local self-reports, one file per session.
They refresh every 15 seconds and on task transitions. A silent worker
becomes stale after 120 seconds. Stale counts describe the last sample.
Stopping normally leaves the final snapshot until manually removed.
Use a trusted directory and exclude snapshots from source control.
Process RSS and cumulative CPU seconds include other work in the same PID.
Never sum them across sessions sharing a PID. The scan may also show
manifest declarations for the same worker. No automatic correlation yet.
The monitor is synchronous on transitions and filesystem errors may
interrupt work. Test in development before enabling in production.

Run `python3 -m pytest -q tests/test_agents.py tests/test_inventory.py tests/test_diagnostics.py`.

## 0.6.1 developer update

Start `openvals agents --watch 1` in the project root. In a second terminal
run `python3 examples/monitor_agent.py` from the same root. No API keys required.

Wrap your existing compiled LangGraph graph or LangChain runnable as follows.

```python
from openvals.diagnostics.agent_adapters import MonitoredAgent

with MonitoredAgent(graph, "support") as agent:
    result = agent.invoke(state)
```

Use the same wrapper for a CrewAI crew.

```python
with MonitoredAgent(crew, "research") as agent:
    result = agent.invoke(inputs={"topic": "quality"})
```

Keep the context open across requests. For async calls use
`await agent.ainvoke(...)`. Crew calls dispatch to kickoff, akickoff or
kickoff_async. For graph streams consume agent.stream or agent.astream
inside the context and explicitly close streams if stopping early.
Each outer call counts once. Cancellation and early close count as failed.
Background work can outlive cancellation. Internal graph nodes, independent
processes and unwrapped calls are invisible. No prompt or result is recorded.
Monitoring is opt-in. Use short non-sensitive worker names.

Run the four focused test modules with
`python3 -m pytest -q tests/test_agents.py tests/test_agent_adapters.py tests/test_inventory.py tests/test_diagnostics.py`.
Optional framework tests skip when their respective libraries are absent.

Installed wheel verification on macOS passed 18 focused tests. LangGraph and CrewAI live tests skipped because both packages were unavailable. LangChain ran locally.
