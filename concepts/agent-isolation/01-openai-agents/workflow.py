"""Greeting Workflow that runs an isolated OpenAI Agents call in one Activity."""

from datetime import timedelta

from cadence import workflow
from cadence.worker import Registry

from activity import RUN_ISOLATED_AGENT_ACTIVITY, run_isolated_agent

WORKFLOW = "IsolatedGreetingWorkflow"


class IsolatedGreetingWorkflow:
    @workflow.run
    async def run(self, prompt: str) -> str:
        return await workflow.execute_activity(
            RUN_ISOLATED_AGENT_ACTIVITY,
            str,
            prompt,
            schedule_to_close_timeout=timedelta(minutes=3),
            start_to_close_timeout=timedelta(minutes=3),
        )


def build_registry() -> Registry:
    registry = Registry()
    registry.workflow(IsolatedGreetingWorkflow)
    registry.register_activity(run_isolated_agent)
    return registry
