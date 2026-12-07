"""Sandbox-side OpenAI Agents SDK program calling host Ollama."""

import asyncio
import os
import sys

os.environ["OPENAI_AGENTS_DISABLE_TRACING"] = "1"

from agents import (
    Agent,
    OpenAIChatCompletionsModel,
    RunConfig,
    Runner,
    set_tracing_disabled,
)
from openai import AsyncOpenAI

OLLAMA_BASE_URL = "http://host.docker.internal:11434/v1"
MODEL = "qwen2.5:0.5b"


async def main(prompt: str) -> None:
    set_tracing_disabled(True)
    client = AsyncOpenAI(
        base_url=OLLAMA_BASE_URL,
        api_key="ollama",
        max_retries=0,
    )
    agent = Agent(
        name="Greeting assistant",
        instructions="Reply with a short, friendly greeting.",
        model=OpenAIChatCompletionsModel(model=MODEL, openai_client=client),
    )
    result = await Runner.run(
        agent,
        prompt,
        run_config=RunConfig(tracing_disabled=True),
    )
    greeting = str(result.final_output or "").strip()
    if not greeting:
        raise SystemExit("Model returned an empty greeting.")
    print(greeting)


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].strip():
        raise SystemExit("Usage: python /app/sandbox_agent.py <prompt>")
    asyncio.run(main(sys.argv[1]))
