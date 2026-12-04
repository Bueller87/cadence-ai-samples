"""Order status Workflow combining Cadence Python with OpenAI Agents."""

from agents import Agent, RunConfig, Runner, function_tool
from cadence import activity, workflow
from cadence.worker import Registry

WORKFLOW = "OrderStatusWorkflow"
LOOKUP_ORDER_STATUS_ACTIVITY = "concept.lookup_order_status"

SYNTHETIC_ORDERS = {
    "123": "Order 123 is out for delivery and scheduled to arrive today by 5:00 PM.",
}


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


def build_registry(model_activities: object) -> Registry:
    registry = Registry()
    registry.workflow(OrderStatusWorkflow)
    registry.register_activity(lookup_order_status)
    registry.register_activities(model_activities)
    return registry
