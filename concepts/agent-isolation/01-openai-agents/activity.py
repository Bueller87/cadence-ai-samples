"""Host Cadence Activity managing one isolated Docker Sandbox microVM via sbx."""

import asyncio
import logging
import uuid

from cadence import activity

logger = logging.getLogger(__name__)

RUN_ISOLATED_AGENT_ACTIVITY = "concept.run_isolated_agent"
SANDBOX_IMAGE = "cadence-concept-agent-isolation-01:local"
OLLAMA_HOST = "localhost:11434"
OLLAMA_CHAT_PATH = "/v1/chat/completions"


async def _run_sbx(*args: str) -> str:
    process = await asyncio.create_subprocess_exec(
        "sbx",
        "--no-input",
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await process.communicate()
    stdout_text = stdout.decode("utf-8", errors="replace")
    stderr_text = stderr.decode("utf-8", errors="replace")
    if process.returncode != 0:
        detail = stderr_text.strip() or stdout_text.strip() or f"exit {process.returncode}"
        raise RuntimeError(f"sbx {' '.join(args)} failed: {detail}")
    return stdout_text


@activity.defn(name=RUN_ISOLATED_AGENT_ACTIVITY)
async def run_isolated_agent(prompt: str) -> str:
    sandbox_name = f"cadence-concept-01-{uuid.uuid4().hex[:8]}"
    created = False
    try:
        # Omit workspace paths, mounts, shared skills, and host MCP servers.
        await _run_sbx(
            "create",
            "--name",
            sandbox_name,
            "--template",
            SANDBOX_IMAGE,
            "--pull",
            "never",
            "--skills",
            "off",
            "--static-mcp",
            "none",
            "--no-progress",
            "shell",
        )
        created = True

        # Allow only the host Ollama chat-completions endpoint for this sandbox.
        await _run_sbx(
            "policy",
            "allow",
            "network",
            "--sandbox",
            sandbox_name,
            "--method",
            "POST",
            "--path",
            OLLAMA_CHAT_PATH,
            OLLAMA_HOST,
        )

        output = await _run_sbx(
            "exec",
            "--no-progress",
            sandbox_name,
            "python",
            "/app/sandbox_agent.py",
            prompt,
        )
        greeting = output.strip()
        if not greeting:
            raise RuntimeError("Sandbox agent returned an empty greeting.")
        return greeting
    finally:
        if created:
            try:
                await _run_sbx("rm", "--force", sandbox_name)
            except RuntimeError as cleanup_error:
                logger.warning(
                    "Sandbox cleanup failed for %s: %s",
                    sandbox_name,
                    cleanup_error,
                )
