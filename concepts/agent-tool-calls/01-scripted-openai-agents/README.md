# Concept 01: Scripted OpenAI Agents tool call

This example shows the smallest practical connection between Cadence Python and
OpenAI Agents tool calling (`Agent`, `Runner`, `function_tool`, `Model`, and
`OpenAIActivities`) using one fixed question: **Where is order 123?**

## Prerequisites

- Python 3.12 or 3.13.
- A local Cadence server at `localhost:7833` with the `cadence-ai-samples`
  domain registered, plus Cadence Web at <http://localhost:8088>. Follow
  [Start local Cadence and register the domain](../../README.md#start-local-cadence-and-register-the-domain).
- No AI provider, API key, or network inference access is required.

## How It Works

In [`workflow.py`](workflow.py), a Cadence Activity (`lookup_order_status`) is
passed directly to an OpenAI Agents `Agent` via `function_tool`:

```python
@activity.defn(name=LOOKUP_ORDER_STATUS_ACTIVITY)
async def lookup_order_status(order_id: str) -> str:
    return SYNTHETIC_ORDERS.get(order_id, f"Order {order_id} was not found.")


class OrderStatusWorkflow:
    @workflow.run
    async def run(self, question: str) -> str:
        agent = Agent(
            name="Order status assistant",
            instructions=(
                "Answer order status questions by calling lookup_order_status "
                "and returning the tool result."
            ),
            model="scripted-order-status-model",
            tools=[function_tool(lookup_order_status)],
        )
        result = await Runner.run(
            agent,
            question,
            run_config=RunConfig(tracing_disabled=True),
        )
        return str(result.final_output)
```

When `Runner.run` executes inside the Workflow, Cadence's OpenAI Agents
integration records every model turn and tool call as Cadence Activities:

```text
OpenAIActivities.invoke_model
-> concept.lookup_order_status
-> OpenAIActivities.invoke_model
```

1. Turn 1 (`OpenAIActivities.invoke_model`) requests
   `lookup_order_status(order_id="123")`.
2. Cadence schedules the `concept.lookup_order_status` Activity on the Worker
   and returns the synthetic order-status string.
3. Turn 2 (`OpenAIActivities.invoke_model`) receives that actual Activity
   output and returns it as the final answer.

The Worker serves model turns through a deterministic `Model` adapter in
[`scripted_model.py`](scripted_model.py). `ScriptedModel` does **not**
understand natural language or perform AI inference; it emits one scripted tool
call and echoes the tool Activity's output so you can observe the real OpenAI
Agents and Cadence integration with zero provider calls or credentials.

## Running the Sample

From `concepts/agent-tool-calls/01-scripted-openai-agents/`:

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -e .
```

Start the Worker in terminal 1 and leave it running:

```bash
.venv/bin/python worker.py
```

In terminal 2 (from the same directory), start one Workflow run:

```bash
.venv/bin/python start.py
```

`start.py` prints the generated `workflow_id` and `run_id` and exits.

Open Cadence Web at <http://localhost:8088>, select the `cadence-ai-samples`
domain, and open the run matching the printed `workflow_id` and `run_id`:

- **Completed Workflow result:**

  ```text
  Order 123 is out for delivery and scheduled to arrive today by 5:00 PM.
  ```

- **History tab Activity sequence:**

  ```text
  OpenAIActivities.invoke_model
  -> concept.lookup_order_status
  -> OpenAIActivities.invoke_model
  ```

## References

Source files in shortest reading order:

1. [`workflow.py`](workflow.py) — synthetic `lookup_order_status` Activity,
   `OrderStatusWorkflow` (`Agent` and `Runner`), and `build_registry`.
2. [`scripted_model.py`](scripted_model.py) — deterministic `Model` adapter
   wired into `OpenAIActivities`.
3. [`worker.py`](worker.py) and [`start.py`](start.py) — fixed zero-option
   Worker and Workflow starter.

Documentation:

- [Cadence Workflow](https://cadenceworkflow.io/)
- [Cadence Server](https://github.com/cadence-workflow/cadence)
- [Cadence Python Client](https://github.com/cadence-workflow/cadence-python-client)
- [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/)
