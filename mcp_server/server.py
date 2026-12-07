"""Make the prediction tool available to the agent."""

from __future__ import annotations

import json
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.mcpserver.tools.base import Tool
from starlette.requests import Request
from starlette.responses import JSONResponse

from mcp_server.predict_machine_failure import (
    INPUT_SCHEMA,
    TOOL_DESCRIPTION,
    call_model_service,
)


def predict_machine_failure(measurements: dict[str, Any]) -> str:
    """Return the model result or explain why the request failed."""
    try:
        result = call_model_service(measurements)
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

    def validate_arguments(
        arguments: dict[str, Any] | None,
    ) -> dict[str, Any]:
        return {"measurements": dict(arguments or {})}

    object.__setattr__(
        tool.fn_metadata, "validate_arguments", validate_arguments
    )
    return tool


mcp = MCPServer(
    name="predictive-maintenance",
    instructions=(
        "Use predict_machine_failure for machine predictions. "
        "Use only the actual model result and report tool failures honestly."
    ),
    tools=[build_tool()],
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