"""Prediction contract checks through a real local Streamable HTTP session."""

import asyncio
from contextlib import asynccontextmanager
import json
import math
import socket
import threading
import time
from unittest.mock import patch

import httpx
import httpx2
import pytest
import uvicorn
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client

from mcp_server.server import mcp
from model_service.schemas import PredictionRequest

MEASUREMENTS = dict(type="L", air_temperature=300.5, process_temperature=310.2,
                    rotational_speed=1500, torque=45.5, tool_wear=120)
NORMAL = dict(prediction=0, failure_probability=0.0021,
              classification_threshold=0.25, model_name="mock-model")
HIGH_RISK = dict(NORMAL, prediction=1, failure_probability=0.9999)
INVALID = [
    dict(MEASUREMENTS, **{field: value})
    for field in ("air_temperature", "process_temperature", "rotational_speed", "torque", "tool_wear")
    for value in ("45.5", True, False, None, -1, math.nan, math.inf, -math.inf)
] + [dict(MEASUREMENTS, type="X"), dict(MEASUREMENTS, air_temperature=0),
     dict(MEASUREMENTS, process_temperature=-1), dict(MEASUREMENTS, rotational_speed=-1),
     dict(MEASUREMENTS, tool_wear=-1), dict(MEASUREMENTS, extra=1),
     *[{key: value for key, value in MEASUREMENTS.items() if key != missing}
       for missing in MEASUREMENTS]]


@pytest.fixture(scope="module")
def mcp_url():
    """Use a reserved ephemeral TCP port and always shut down the test server."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen(128)
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(
            mcp.streamable_http_app(stateless_http=True, json_response=True),
            log_level="error", lifespan="on",
        ))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    pytest.fail("Local MCP server failed to start")
                time.sleep(0.01)
            yield f"http://127.0.0.1:{port}"
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            assert not thread.is_alive(), "Local MCP server did not stop"


@asynccontextmanager
async def session_at(url):
    async with streamable_http_client(url + "/mcp") as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()
            yield session


def mock_response(payload):
    return httpx.Response(200, json=payload, request=httpx.Request("POST", "http://mock/predict"))


def text_result(result):
    return "\n".join(block.text for block in result.content if hasattr(block, "text"))


def test_health_and_prediction_schema(mcp_url):
    async def exercise():
        async with httpx2.AsyncClient() as client:
            response = await client.get(mcp_url + "/health")
            assert response.status_code == 200 and response.json() == {"status": "ok"}
        async with session_at(mcp_url) as session:
            tools = (await session.list_tools()).tools
            prediction = next(t for t in tools if t.name == "predict_machine_failure")
            assert prediction.description
            assert prediction.input_schema == PredictionRequest.model_json_schema()
    asyncio.run(exercise())


@pytest.mark.parametrize("expected", [NORMAL, HIGH_RISK])
def test_prediction_json_text_contract(mcp_url, expected):
    async def exercise():
        async with session_at(mcp_url) as session:
            measurements = dict(MEASUREMENTS, torque=65.0, tool_wear=240) if expected is HIGH_RISK else MEASUREMENTS
            with patch("mcp_server.predict_machine_failure.httpx.Client") as client:
                post = client.return_value.__enter__.return_value.post
                post.return_value = mock_response(expected)
                result = await session.call_tool("predict_machine_failure", measurements)
                assert not result.is_error
                assert result.structured_content is None
                assert json.loads(text_result(result)) == expected
                assert post.call_args.kwargs["json"] == measurements
    asyncio.run(exercise())


@pytest.mark.parametrize("measurements", INVALID)
def test_invalid_inputs_never_reach_model(mcp_url, measurements):
    async def exercise():
        async with session_at(mcp_url) as session:
            with patch("mcp_server.predict_machine_failure.httpx.Client") as client:
                result = await session.call_tool("predict_machine_failure", measurements)
                assert result.is_error
                client.assert_not_called()
    asyncio.run(exercise())


@pytest.mark.parametrize("error,expected", [
    (httpx.ReadTimeout("mock timeout"), "timed out"),
    (httpx.ConnectError("mock unavailable"), "Cannot reach"),
])
def test_model_connection_errors(mcp_url, error, expected):
    async def exercise():
        async with session_at(mcp_url) as session:
            with patch("mcp_server.predict_machine_failure.httpx.Client") as client:
                client.return_value.__enter__.return_value.post.side_effect = error
                result = await session.call_tool("predict_machine_failure", MEASUREMENTS)
                assert result.is_error and expected in text_result(result)
    asyncio.run(exercise())


@pytest.mark.parametrize("payload", [{}, dict(NORMAL, failure_probability=2), dict(NORMAL, prediction=3), "not a prediction"])
def test_malformed_model_responses(mcp_url, payload):
    async def exercise():
        async with session_at(mcp_url) as session:
            with patch("mcp_server.predict_machine_failure.httpx.Client") as client:
                client.return_value.__enter__.return_value.post.return_value = mock_response(payload)
                result = await session.call_tool("predict_machine_failure", MEASUREMENTS)
                assert result.is_error and "invalid prediction response" in text_result(result)
    asyncio.run(exercise())


@pytest.mark.parametrize("status,expected", [(422, "rejected the machine parameters"), (503, "HTTP 503")])
def test_model_http_error_status(mcp_url, status, expected):
    async def exercise():
        async with session_at(mcp_url) as session:
            with patch("mcp_server.predict_machine_failure.httpx.Client") as client:
                client.return_value.__enter__.return_value.post.return_value = httpx.Response(
                    status, request=httpx.Request("POST", "http://mock/predict"),
                )
                response = await session.call_tool("predict_machine_failure", MEASUREMENTS)
                assert response.is_error and expected in text_result(response)
    asyncio.run(exercise())


def test_model_invalid_json_response(mcp_url):
    async def exercise():
        async with session_at(mcp_url) as session:
            with patch("mcp_server.predict_machine_failure.httpx.Client") as client:
                client.return_value.__enter__.return_value.post.return_value = httpx.Response(
                    200, text="not JSON", request=httpx.Request("POST", "http://mock/predict"),
                )
                response = await session.call_tool("predict_machine_failure", MEASUREMENTS)
                assert response.is_error and "invalid prediction response" in text_result(response)
    asyncio.run(exercise())
