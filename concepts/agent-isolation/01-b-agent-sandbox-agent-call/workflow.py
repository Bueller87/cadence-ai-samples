"""Greeting Workflow that runs an Agent Sandbox call in one Activity."""

from datetime import timedelta

from cadence import workflow
from cadence.worker import Registry

from activity import RUN_AGENT_SANDBOX_AGENT_ACTIVITY, run_agent_sandbox_agent

WORKFLOW = "AgentSandboxGreetingWorkflow"


class AgentSandboxGreetingWorkflow:
    @workflow.run
    async def run(self, prompt: str) -> str:
        return await workflow.execute_activity(
            RUN_AGENT_SANDBOX_AGENT_ACTIVITY,
            str,
            prompt,
            schedule_to_close_timeout=timedelta(minutes=3),
            start_to_close_timeout=timedelta(minutes=3),
        )


def build_registry() -> Registry:
    registry = Registry()
    registry.workflow(AgentSandboxGreetingWorkflow)
    registry.register_activity(run_agent_sandbox_agent)
    return registry
