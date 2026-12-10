"""Host Cadence Activity managing one Kubernetes Agent Sandbox via the Python SDK."""

import asyncio
import logging
import shlex

from cadence import activity
from k8s_agent_sandbox import SandboxClient
from kubernetes import config as k8s_config

logger = logging.getLogger(__name__)

RUN_AGENT_SANDBOX_AGENT_ACTIVITY = "concept.run_agent_sandbox_agent"
KUBE_CONTEXT = "kind-cadence-concept-01-b"
NAMESPACE = "cadence-concept-01-b"
WARM_POOL = "agent-sandbox-greeting-pool"
SANDBOX_READY_TIMEOUT_SECONDS = 60
COMMAND_TIMEOUT_SECONDS = 100


def _run_in_sandbox(prompt: str) -> str:
    api_client = k8s_config.new_client_from_config(context=KUBE_CONTEXT)
    client = SandboxClient(api_client=api_client)
    sandbox = None
    try:
        sandbox = client.create_sandbox(
            warmpool=WARM_POOL,
            namespace=NAMESPACE,
            sandbox_ready_timeout=SANDBOX_READY_TIMEOUT_SECONDS,
        )
        command = f"python /app/sandbox_agent.py {shlex.quote(prompt)}"
        result = sandbox.commands.run(command, timeout=COMMAND_TIMEOUT_SECONDS)
        if result.exit_code != 0:
            detail = result.stderr.strip() or result.stdout.strip() or f"exit {result.exit_code}"
            raise RuntimeError(f"Sandbox agent failed: {detail}")
        greeting = result.stdout.strip()
        if not greeting:
            raise RuntimeError("Sandbox agent returned an empty greeting.")
        return greeting
    finally:
        if sandbox is not None:
            try:
                sandbox.terminate()
            except Exception as cleanup_error:
                logger.warning(
                    "Sandbox cleanup failed for %s: %s",
                    sandbox.claim_name,
                    cleanup_error,
                )


@activity.defn(name=RUN_AGENT_SANDBOX_AGENT_ACTIVITY)
async def run_agent_sandbox_agent(prompt: str) -> str:
    return await asyncio.to_thread(_run_in_sandbox, prompt)
