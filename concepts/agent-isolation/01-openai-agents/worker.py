"""Run the fixed local Cadence Worker on the host for Concept 01."""

import asyncio
import logging

import cadence
from cadence.contrib.pydantic import PydanticDataConverter
from cadence.worker import Worker

from workflow import build_registry

TARGET = "localhost:7833"
DOMAIN = "cadence-ai-samples"
TASK_LIST = "concept-01-agent-isolation"


async def main() -> None:
    client = cadence.Client(
        domain=DOMAIN,
        target=TARGET,
        data_converter=PydanticDataConverter(),
    )
    worker = Worker(client, TASK_LIST, build_registry())
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    async with worker:
        print(f"Worker polling domain={DOMAIN} task_list={TASK_LIST}")
        await asyncio.Event().wait()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Worker stopped")
