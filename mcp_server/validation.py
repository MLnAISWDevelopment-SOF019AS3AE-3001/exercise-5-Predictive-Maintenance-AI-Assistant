"""Validate raw MCP arguments before SDK coercion or extra-field filtering."""

from collections.abc import Mapping
from typing import Any

from mcp.server.context import CallNext, HandlerResult, ServerMiddleware, ServerRequestContext
from mcp.types import CallToolResult, TextContent
from pydantic import BaseModel, ValidationError


def strict_tool_inputs(schemas: Mapping[str, type[BaseModel]]) -> ServerMiddleware[Any]:
    """Build public MCP request middleware using the tools' input models."""
    async def validate(ctx: ServerRequestContext[Any], call_next: CallNext) -> HandlerResult:
        if ctx.method == "tools/call" and ctx.params is not None:
            schema = schemas.get(ctx.params.get("name"))
            if schema is not None:
                try:
                    schema.model_validate(ctx.params.get("arguments", {}), strict=True)
                except ValidationError as exc:
                    return CallToolResult(
                        content=[TextContent(type="text", text=f"Invalid tool arguments: {exc}")],
                        is_error=True,
                    )
        return await call_next(ctx)

    return validate
