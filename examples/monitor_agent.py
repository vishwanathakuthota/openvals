"""Run alongside openvals agents --watch 1 from the same directory."""
import time

from openvals.diagnostics.agent_adapters import MonitoredAgent


class Demo:
    def invoke(self, seconds):
        time.sleep(seconds)
        return "done"


if __name__ == "__main__":
    with MonitoredAgent(Demo(), "demo") as agent:
        print("Idle for 5 seconds, then busy for 10 seconds")
        time.sleep(5)
        print(agent.invoke(10))
        time.sleep(5)
