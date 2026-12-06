"""Run the maintenance assistant and its prediction tool."""

from __future__ import annotations

import hmac
import json
import logging
import os
from contextlib import AsyncExitStack
from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client
from openai import AsyncOpenAI, OpenAIError
from pydantic import BaseModel, ConfigDict, Field

logger = logging.getLogger(__name__)
CHAT_MODEL = os.getenv("DEMO_LLM_MODEL", "google/gemma-4-31b-it")
AITTA_BASE_URL = os.getenv("AITTA_BASE_URL", "https://aitta-api.csc.fi/openai/v1")
MAX_ROUNDS = 4

MODES = {
    "estimate": ("predict_machine_failure",),
    "model-alone": (),
}

# Scope rule for our predictive-maintenance assistant.
SCOPE_RULE = """Only answer the questions which are related to the predictive-maintenance
study, the machine measurements provided by the user, and the machine failure
predictions and probabilities returned by the prediction tool.

You have to kindly decline any other kinds of questions outside this scope. Be polite while you decline the question
and do not provide any kind of unrelated information or use other
resources or knowledge as a substitute for the available tools.

If the required machine measurements are unavailable to you, ask the user to
provide them instead of inventing any values. If the prediction tool is unavailable
or fails, explain that politely and also redirect the conversation to the
predictive-maintenance study instead of inventing a prediction or probability.

Explain that the model was trained using synthetic data and gives an educational
estimate. It cannot guarantee that a machine is safe, predict an exact failure
date, or tell how much useful life remains.
"""

SYSTEM_PROMPT = f"""You are the Predictive Maintenance AI Assistant.
You may use only the tools offered for this turn.
predict_machine_failure calls the trained Gradient Boosting model. Its inputs are:
- type: product variant L, M, or H
- air_temperature: Kelvin
- process_temperature: Kelvin
- rotational_speed: RPM
- torque: Nm
- tool_wear: minutes
Both temperatures must be positive; the other numerical inputs must be non-negative.
Clarify ambiguous units or missing values before requesting a prediction.
Explain the returned prediction (0 normal, 1 failure-related) and model-estimated probability.
Use the returned classification and threshold. Do not substitute your own threshold.
These probabilities are not calibrated real-world failure probabilities.
Do not invent model calls, model results, causes of failure, or completed maintenance actions.
Scope rule:
{SCOPE_RULE}
"""


def require_course_password(x_course_password: str | None = Header(default=None)) -> None:
    expected = os.getenv("COURSE_PASSWORD", "").strip()
    if not expected:
        raise HTTPException(503, "Application password is not configured.")
    if not hmac.compare_digest((x_course_password or "").encode(), expected.encode()):
        raise HTTPException(401, "Application password required.")


router = APIRouter(dependencies=[Depends(require_course_password)])


class AskRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    question: str = Field(min_length=1, max_length=4000)
    mode: Literal["estimate", "model-alone"] = "estimate"


class TraceStep(BaseModel):
    tool: str
    arguments: dict[str, Any]
    result: str
    is_error: bool = False


class AskResponse(BaseModel):
    answer: str
    mode: str
    trace: list[TraceStep]


def mcp_url() -> str:
    base = os.getenv("MCP_URL", "http://127.0.0.1:8000").rstrip("/")
    return base if base.endswith("/mcp") else base + "/mcp"


def chat_client() -> AsyncOpenAI:
    key = os.getenv("AITTA_API_KEY", "").strip()
    if not key:
        raise HTTPException(503, "AITTA_API_KEY is not configured.")
    return AsyncOpenAI(api_key=key, base_url=AITTA_BASE_URL, timeout=600.0, max_retries=0)


def tools_for(mode: str, listed: Any) -> list[dict[str, Any]]:
    specs = []
    for tool in listed.tools:
        if tool.name not in MODES[mode]:
            continue
        schema = getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", None)
        specs.append({
            "type": "function",
            "function": {"name": tool.name, "description": tool.description or "", "parameters": schema},
        })
    return specs


def _message_dict(message: Any) -> dict[str, Any]:
    payload = {"role": "assistant", "content": message.content or ""}
    if message.tool_calls:
        payload["tool_calls"] = [
            {"id": call.id, "type": "function", "function": {
                "name": call.function.name, "arguments": call.function.arguments or "{}",
            }}
            for call in message.tool_calls
        ]
    return payload


def _result_text(result: Any) -> str:
    return "\n".join(block.text for block in result.content if getattr(block, "text", None))


async def run_turn(client: Any, question: str, tools: list[dict[str, Any]], session: Any) -> tuple[str, list[dict[str, Any]]]:
    """Let the model answer or use a tool, with up to four model calls."""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    trace = []
    offered = {tool["function"]["name"] for tool in tools}
    for _round in range(MAX_ROUNDS):
        kwargs = {"model": CHAT_MODEL, "messages": messages}
        if tools:
            kwargs.update(tools=tools, tool_choice="auto")
        response = await client.chat.completions.create(**kwargs)
        message = response.choices[0].message
        if not message.tool_calls:
            return (message.content or "").strip(), trace
        messages.append(_message_dict(message))
        for call in message.tool_calls:
            name = call.function.name
            arguments = {}
            is_error = False
            try:
                arguments = json.loads(call.function.arguments or "{}")
                if not isinstance(arguments, dict):
                    arguments = {}
                    raise ValueError("Tool arguments must be a JSON object.")
                if name not in offered or session is None:
                    raise ValueError("The requested tool is not available in this mode.")
                returned = await session.call_tool(name, arguments)
                is_error = bool(getattr(returned, "is_error", False) or getattr(returned, "isError", False))
                result = _result_text(returned)
                if not result:
                    result, is_error = "The tool returned an empty result.", True
            except ValueError as exc:
                result, is_error = str(exc), True
            except Exception:
                logger.exception("MCP prediction call failed")
                result, is_error = "The prediction tool could not be reached.", True
            trace.append({"tool": name, "arguments": arguments, "result": result, "is_error": is_error})
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
            if is_error:
                return "No prediction could be obtained. " + result, trace
    return "The agent reached its step limit before completing an answer.", trace


@router.post("/query", response_model=AskResponse)
async def query(body: AskRequest) -> AskResponse:
    try:
        async with chat_client() as client, AsyncExitStack() as stack:
            session = None
            tools = []
            if MODES[body.mode]:
                streams = await stack.enter_async_context(streamable_http_client(mcp_url()))
                session = await stack.enter_async_context(ClientSession(*streams))
                await session.initialize()
                tools = tools_for(body.mode, await session.list_tools())
                if not tools:
                    raise HTTPException(502, "MCP did not advertise the prediction tool.")
            answer, trace = await run_turn(client, body.question, tools, session)
            return AskResponse(answer=answer, mode=body.mode, trace=[TraceStep(**step) for step in trace])
    except HTTPException:
        raise
    except OpenAIError as exc:
        logger.exception("Aitta request failed")
        raise HTTPException(502, "Aitta could not complete the request. No prediction is available.") from exc
    except Exception as exc:
        logger.exception("Agent request failed")
        raise HTTPException(502, "The agent could not complete the MCP connection or request.") from exc
