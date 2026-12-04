"""Start one fixed Concept 01 agent-isolation Workflow run on local Cadence."""

import asyncio
from datetime import timedelta
import uuid

import cadence
from cadence.contrib.pydantic import PydanticDataConverter

from workflow import WORKFLOW

TARGET = "localhost:7833"
DOMAIN = "cadence-ai-samples"
TASK_LIST = "concept-01-agent-isolation"
PROMPT = "Say hello in one short sentence."


async def main() -> None:
    client = cadence.Client(
        domain=DOMAIN,
        target=TARGET,
        data_converter=PydanticDataConverter(),
    )
    workflow_id = f"concept-01-agent-isolation-{uuid.uuid4().hex[:8]}"
    try:
        execution = await client.start_workflow(
            WORKFLOW,
            PROMPT,
            task_list=TASK_LIST,
            workflow_id=workflow_id,
            execution_start_to_close_timeout=timedelta(minutes=5),
            task_start_to_close_timeout=timedelta(seconds=30),
        )
    finally:
        await client.close()
    print(f"workflow_id={execution.workflow_id}")
    print(f"run_id={execution.run_id}")


if __name__ == "__main__":
    asyncio.run(main())
