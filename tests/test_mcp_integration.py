"""Both tools and combined workflows over real local Streamable HTTP."""

import asyncio
import json
import math
from unittest.mock import patch

import pytest

from mcp_server.calculate_maintenance_priority import MaintenancePriorityResponse
from model_service.schemas import PredictionRequest
from test_mcp_prediction import (
    HIGH_RISK, MEASUREMENTS, NORMAL, mcp_url, mock_response, session_at, text_result,
)


def test_exact_discovery_and_schemas(mcp_url):
    async def exercise():
        async with session_at(mcp_url) as session:
            tools = {tool.name: tool for tool in (await session.list_tools()).tools}
            assert set(tools) == {"predict_machine_failure", "calculate_maintenance_priority"}
            prediction = tools["predict_machine_failure"]
            assert "deployed trained model" in prediction.description
            assert prediction.input_schema == PredictionRequest.model_json_schema()
            maintenance = tools["calculate_maintenance_priority"]
            assert "illustrative educational rules" in maintenance.description
            assert "classification threshold" in maintenance.description
            schema = maintenance.input_schema
            assert schema["type"] == "object"
            assert schema["required"] == ["failure_probability"]
            assert schema["additionalProperties"] is False
            assert set(schema["properties"]) == {"failure_probability"}
            field = schema["properties"]["failure_probability"]
            assert field["type"] == "number" and field["minimum"] == 0 and field["maximum"] == 1
            assert maintenance.output_schema == MaintenancePriorityResponse.model_json_schema()
    asyncio.run(exercise())


@pytest.mark.parametrize("probability,priority", [
    (0.0, "LOW"), (0.05, "LOW"), (math.nextafter(0.10, -math.inf), "LOW"),
    (0.10, "MODERATE"), (0.20, "MODERATE"), (math.nextafter(0.25, -math.inf), "MODERATE"),
    (0.25, "HIGH"), (0.50, "HIGH"), (math.nextafter(0.75, -math.inf), "HIGH"),
    (0.75, "CRITICAL"), (0.85, "CRITICAL"), (1.0, "CRITICAL"),
])
def test_maintenance_over_http(mcp_url, probability, priority):
    async def exercise():
        async with session_at(mcp_url) as session:
            result = await session.call_tool("calculate_maintenance_priority", {"failure_probability": probability})
            assert not result.is_error
            validated = MaintenancePriorityResponse.model_validate(result.structured_content)
            assert validated.priority == priority
            assert validated.failure_probability == probability
            assert validated.inspection_recommended is (priority in {"HIGH", "CRITICAL"})
            assert json.loads(text_result(result)) == validated.model_dump()
            assert set(result.structured_content) == {
                "failure_probability", "priority", "recommended_action", "inspection_recommended", "explanation",
            }
    asyncio.run(exercise())


@pytest.mark.parametrize("arguments", [
    {"failure_probability": value}
    for value in (-0.1, 1.1, "0.5", "invalid", True, False, None, math.nan, math.inf, -math.inf, [], {})
] + [{}, {"failure_probability": 0.5, "extra": 1}])
def test_invalid_maintenance_inputs_rejected_before_execution(mcp_url, arguments):
    async def exercise():
        async with session_at(mcp_url) as session:
            # Failure before call_next proves SDK coercion/filtering cannot hide invalid inputs.
            with patch("mcp_server.server.mcp.call_tool") as execute:
                result = await session.call_tool("calculate_maintenance_priority", arguments)
                assert result.is_error and "Invalid tool arguments" in text_result(result)
                execute.assert_not_called()
    asyncio.run(exercise())


@pytest.mark.parametrize("prediction,priority,action", [
    (NORMAL, "LOW", "Continue routine monitoring."),
    (HIGH_RISK, "CRITICAL", "Request prompt assessment by a qualified maintenance technician."),
])
def test_prediction_to_maintenance_workflow(mcp_url, prediction, priority, action):
    async def exercise():
        async with session_at(mcp_url) as session:
            measurements = dict(MEASUREMENTS, torque=65.0, tool_wear=240) if prediction is HIGH_RISK else MEASUREMENTS
            with patch("mcp_server.predict_machine_failure.httpx.Client") as client:
                client.return_value.__enter__.return_value.post.return_value = mock_response(prediction)
                predicted = await session.call_tool("predict_machine_failure", measurements)
                assert not predicted.is_error
                actual = json.loads(text_result(predicted))
                assert actual == prediction
                result = await session.call_tool("calculate_maintenance_priority", {
                    "failure_probability": actual["failure_probability"],
                })
                assert not result.is_error
                assert result.structured_content["failure_probability"] == actual["failure_probability"]
                assert result.structured_content["priority"] == priority
                assert result.structured_content["recommended_action"] == action
    asyncio.run(exercise())
