"""Contract and validation tests for educational maintenance priorities."""

import json
import math
import socket
import sqlite3
import subprocess

import pytest
from pydantic import ValidationError

from mcp_server.calculate_maintenance_priority import (
    MaintenancePriorityResponse,
    calculate_maintenance_priority,
)


CASES = [
    (0.0, "LOW"),
    (0.05, "LOW"),
    (math.nextafter(0.10, -math.inf), "LOW"),
    (0.10, "MODERATE"),
    (0.20, "MODERATE"),
    (math.nextafter(0.25, -math.inf), "MODERATE"),
    (0.25, "HIGH"),
    (0.50, "HIGH"),
    (math.nextafter(0.75, -math.inf), "HIGH"),
    (0.75, "CRITICAL"),
    (0.85, "CRITICAL"),
    (1.0, "CRITICAL"),
]
ACTIONS = {
    "LOW": "Continue routine monitoring.",
    "MODERATE": "Review operating conditions and increase monitoring.",
    "HIGH": "Arrange a maintenance inspection.",
    "CRITICAL": "Request prompt assessment by a qualified maintenance technician.",
}
FIELDS = {
    "failure_probability", "priority", "recommended_action",
    "inspection_recommended", "explanation",
}


@pytest.mark.parametrize("probability,priority", CASES)
def test_priority_and_response_contract(probability, priority):
    result = calculate_maintenance_priority(probability)

    assert isinstance(result, MaintenancePriorityResponse)
    assert set(result.model_dump()) == FIELDS
    assert result.failure_probability == probability
    assert result.priority == priority
    assert result.recommended_action == ACTIONS[priority]
    assert result.inspection_recommended is (priority in {"HIGH", "CRITICAL"})
    assert "illustrative educational rules" in result.explanation
    assert "not scientifically validated industrial safety thresholds" in result.explanation
    assert "do not establish machine safety" in result.explanation
    encoded = json.dumps(result.model_dump(), allow_nan=False)
    assert json.loads(encoded) == result.model_dump()
    assert json.loads(result.model_dump_json()) == result.model_dump()
    assert MaintenancePriorityResponse.model_validate_json(encoded) == result


@pytest.mark.parametrize("value,error_type", [
    (-0.1, "greater_than_equal"),
    (math.nextafter(0.0, -math.inf), "greater_than_equal"),
    (1.1, "less_than_equal"),
    (math.nextafter(1.0, math.inf), "less_than_equal"),
    ("0.5", "float_type"),
    ("invalid", "float_type"),
    (True, "float_type"),
    (False, "float_type"),
    (None, "float_type"),
    (math.nan, "finite_number"),
    (math.inf, "finite_number"),
    (-math.inf, "finite_number"),
    ([], "float_type"),
    ({}, "float_type"),
])
def test_invalid_probability(value, error_type):
    with pytest.raises(ValidationError) as caught:
        calculate_maintenance_priority(value)
    assert caught.value.errors()[0]["type"] == error_type


@pytest.mark.parametrize("arguments,error_type", [
    ({}, "missing_argument"),
    ({"failure_probability": 0.5, "unexpected": 1}, "unexpected_keyword_argument"),
])
def test_invalid_keyword_arguments(arguments, error_type):
    with pytest.raises(ValidationError) as caught:
        calculate_maintenance_priority(**arguments)
    assert caught.value.errors()[0]["type"] == error_type


def test_unexpected_positional_argument():
    with pytest.raises(ValidationError) as caught:
        calculate_maintenance_priority(0.5, 0.6)
    assert caught.value.errors()[0]["type"] == "unexpected_positional_argument"


@pytest.mark.parametrize("probability", [0, 1])
def test_integer_probability_is_accepted(probability):
    assert calculate_maintenance_priority(probability).failure_probability == probability


@pytest.mark.parametrize("field,value,error_type", [
    ("failure_probability", -0.1, "greater_than_equal"),
    ("failure_probability", 1.1, "less_than_equal"),
    ("failure_probability", "0.5", "float_type"),
    ("failure_probability", True, "float_type"),
    ("failure_probability", math.nan, "finite_number"),
    ("failure_probability", math.inf, "finite_number"),
    ("failure_probability", -math.inf, "finite_number"),
    ("priority", "URGENT", "literal_error"),
    ("recommended_action", 123, "string_type"),
    ("inspection_recommended", "true", "bool_type"),
    ("inspection_recommended", 1, "bool_type"),
    ("explanation", None, "string_type"),
    ("unexpected", "value", "extra_forbidden"),
])
def test_response_schema_rejects_invalid_values(field, value, error_type):
    payload = calculate_maintenance_priority(0.5).model_dump()
    payload[field] = value
    with pytest.raises(ValidationError) as caught:
        MaintenancePriorityResponse.model_validate(payload)
    assert any(
        error["loc"] == (field,) and error["type"] == error_type
        for error in caught.value.errors()
    )


@pytest.mark.parametrize("field", sorted(FIELDS))
def test_response_schema_requires_every_field(field):
    payload = calculate_maintenance_priority(0.5).model_dump()
    del payload[field]
    with pytest.raises(ValidationError) as caught:
        MaintenancePriorityResponse.model_validate(payload)
    assert caught.value.errors()[0]["loc"] == (field,)
    assert caught.value.errors()[0]["type"] == "missing"


@pytest.mark.parametrize("probability,priority", CASES)
def test_deterministic_without_external_services(monkeypatch, probability, priority):
    def forbidden(*args, **kwargs):
        pytest.fail("Maintenance priority must not access external services")

    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket.socket, "connect_ex", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(sqlite3, "connect", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)

    results = [calculate_maintenance_priority(probability) for _ in range(5)]
    assert all(result == results[0] for result in results)
    assert results[0].priority == priority
