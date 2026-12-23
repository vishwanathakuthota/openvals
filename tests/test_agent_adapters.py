import asyncio
import pytest
from openvals.diagnostics.agent_adapters import MonitoredAgent
from openvals.diagnostics.agents import workers


def test_crew(tmp_path):
    class Crew:
        def kickoff(self, *, inputs):
            assert workers(tmp_path)[0][0]["state"] == "busy"
            return inputs

        async def kickoff_async(self, **kwargs):
            return self.kickoff(**kwargs)

    with MonitoredAgent(Crew(), "research", tmp_path) as agent:
        assert agent.invoke(inputs=1) == 1
        assert asyncio.run(agent.ainvoke(inputs=2)) == 2
        assert agent.monitor.completed == 2


def test_graph(tmp_path):
    class Graph:
        def invoke(self, value):
            raise RuntimeError("private")

        async def ainvoke(self, value):
            raise asyncio.CancelledError()

        def stream(self, value):
            yield value

        async def astream(self, value):
            yield value

    async def consume(agent):
        return [i async for i in agent.astream(2)]

    with MonitoredAgent(Graph(), "graph", tmp_path) as agent:
        with pytest.raises(RuntimeError):
            agent.invoke(1)
        with pytest.raises(asyncio.CancelledError):
            asyncio.run(agent.ainvoke(1))
        assert list(agent.stream(3)) == [3]
        assert asyncio.run(consume(agent)) == [2]
        assert agent.monitor.failed == agent.monitor.completed == 2
        assert "private" not in agent.monitor.path.read_text()


def test_langchain(tmp_path):
    runnable = pytest.importorskip("langchain_core.runnables").RunnableLambda(lambda x: x+1)
    with MonitoredAgent(runnable, "chain", tmp_path) as agent:
        assert agent.invoke(1) == 2
        assert asyncio.run(agent.ainvoke(2)) == 3


def test_langgraph(tmp_path):
    graph = pytest.importorskip("langgraph.graph")
    builder = graph.StateGraph(dict)
    builder.add_node("echo", lambda state: state)
    builder.set_entry_point("echo")
    builder.set_finish_point("echo")
    with MonitoredAgent(builder.compile(), "graph", tmp_path) as agent:
        assert agent.invoke({"x": 2}) == {"x": 2}


def test_crewai_local(tmp_path):
    crewai = pytest.importorskip("crewai")
    class LocalModel(crewai.BaseLLM):
        def call(self, messages, *args, **kwargs):
            return "Final Answer: local-ok"
    role = crewai.Agent(role="tester", goal="Return local-ok", backstory="Test",
                        llm=LocalModel(model="local"))
    task = crewai.Task(description="Return local-ok", expected_output="local-ok", agent=role)
    crew = crewai.Crew(agents=[role], tasks=[task])
    with MonitoredAgent(crew, "crew", tmp_path) as agent:
        assert "local-ok" in str(agent.invoke(inputs={}))
