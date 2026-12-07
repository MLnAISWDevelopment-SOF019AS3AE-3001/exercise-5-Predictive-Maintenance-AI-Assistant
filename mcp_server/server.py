"""Make the prediction tool available to the agent."""

from __future__ import annotations

import json
from typing import Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.mcpserver.tools.base import Tool
from starlette.requests import Request
from starlette.responses import JSONResponse
from pydantic import ConfigDict, validate_call
from model_service.schemas import PredictionRequest
from mcp_server.validation import strict_tool_inputs

from mcp_server.predict_machine_failure import (
    INPUT_SCHEMA,
    TOOL_DESCRIPTION,
    call_model_service,
)


@validate_call(config=ConfigDict(strict=True))
def predict_machine_failure(
    type: Literal["L", "M", "H"],
    air_temperature: float,
    process_temperature: float,
    rotational_speed: float,
    torque: float,
    tool_wear: float,
) -> str:
    """Return the model result or explain why the request failed."""
    try:
        result = call_model_service(dict(
            type=type, air_temperature=air_temperature,
            process_temperature=process_temperature, rotational_speed=rotational_speed,
            torque=torque, tool_wear=tool_wear,
        ))
    except (ValueError, RuntimeError) as exc:
        raise ToolError(str(exc)) from exc
    return json.dumps(result, allow_nan=False)


def build_tool() -> Tool:
    """Add the prediction tool to the MCP server."""
    tool = Tool.from_function(
        predict_machine_failure,
        name="predict_machine_failure",
        description=TOOL_DESCRIPTION,
        structured_output=False,
    )
    tool.parameters = INPUT_SCHEMA

    return tool


mcp = MCPServer(
    name="predictive-maintenance",
    instructions=(
        "Use predict_machine_failure for machine predictions. "
        "Use only the actual model result and report tool failures honestly."
    ),
    tools=[build_tool()],
    middleware=[strict_tool_inputs({"predict_machine_failure": PredictionRequest})],
)


@mcp.custom_route("/health", methods=["GET"])
async def health(_request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


if __name__ == "__main__":
    mcp.run(
        transport="streamable-http",
        host="0.0.0.0",
        port=8000,
        stateless_http=True,
        json_response=True,
    )
