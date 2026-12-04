"""Deterministic OpenAI Agents Model adapter with no inference or network calls."""

import json
import os
from typing import Any

from agents import Model, ModelResponse, Usage
from cadence.contrib.openai import OpenAIActivities
from openai.types.responses import (
    ResponseFunctionToolCall,
    ResponseOutputMessage,
    ResponseOutputText,
)

CALL_ID = "scripted-call-1"


class ScriptedModel(Model):
    """Requests lookup_order_status("123"), then returns the tool's actual output."""

    async def get_response(self, *args: Any, **kwargs: Any) -> ModelResponse:
        model_input = kwargs["input"]
        tool_results = (
            [
                item
                for item in model_input
                if isinstance(item, dict) and item.get("type") == "function_call_output"
            ]
            if isinstance(model_input, list)
            else []
        )

        if tool_results:
            tool_output = str(tool_results[-1].get("output", "")).strip()
            return _response(
                ResponseOutputMessage(
                    id="scripted-message-1",
                    role="assistant",
                    status="completed",
                    type="message",
                    content=[
                        ResponseOutputText(
                            text=tool_output,
                            annotations=[],
                            type="output_text",
                        )
                    ],
                )
            )

        return _response(
            ResponseFunctionToolCall(
                call_id=CALL_ID,
                name="lookup_order_status",
                arguments=json.dumps({"order_id": "123"}),
                type="function_call",
            )
        )

    def stream_response(self, *args: Any, **kwargs: Any) -> Any:
        raise NotImplementedError("the Cadence adapter does not stream")


def _response(item: Any) -> ModelResponse:
    return ModelResponse(output=[item], usage=Usage(), response_id=None)


class ScriptedModelProvider:
    def get_model(self, _model_name: str | None = None) -> Model:
        return ScriptedModel()


class ScriptedOpenAIActivities(OpenAIActivities):
    def __init__(self) -> None:
        self._openai_provider = ScriptedModelProvider()


def scripted_model_activities() -> OpenAIActivities:
    # CadenceModel constructs a local OpenAIActivities proxy in Workflow code,
    # whose OpenAI client requires a key even though no network call is made.
    os.environ.setdefault("OPENAI_API_KEY", "not-used")
    return ScriptedOpenAIActivities()
