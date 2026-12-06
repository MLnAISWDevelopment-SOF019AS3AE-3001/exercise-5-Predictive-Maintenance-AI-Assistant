
from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient

from model_service.main import app


VALID_INPUT = {
    "type": "L",
    "air_temperature": 300.5,
    "process_temperature": 310.2,
    "rotational_speed": 1500,
    "torque": 45.5,
    "tool_wear": 120,
}


@pytest.fixture
def api_client():

    predictor = Mock()

    predictor.model_name = "gradient_boosting_optimized"

    predictor.predict.return_value = {
        "prediction": 0,
        "failure_probability": 0.10,
        "classification_threshold": 0.25,
        "model_name": "gradient_boosting_optimized",
    }

    with patch(
        "model_service.main.MachineFailurePredictor",
        return_value=predictor,
    ) as loader:

        with TestClient(app) as client:

            yield client, predictor, loader


def test_health_endpoint(api_client):

    client, predictor, _ = api_client

    response = client.get("/health")

    assert response.status_code == 200

    assert response.json() == {
        "status": "healthy",
        "model_loaded": True,
        "model_name": "gradient_boosting_optimized",
    }

    predictor.predict.assert_not_called()


def test_normal_prediction(api_client):

    client, predictor, _ = api_client

    response = client.post(
        "/predict",
        json=VALID_INPUT,
    )

    assert response.status_code == 200

    assert response.json() == {
        "prediction": 0,
        "failure_probability": 0.10,
        "classification_threshold": 0.25,
        "model_name": "gradient_boosting_optimized",
    }

    predictor.predict.assert_called_once_with(
        machine_type="L",
        air_temperature=300.5,
        process_temperature=310.2,
        rotational_speed=1500.0,
        torque=45.5,
        tool_wear=120.0,
    )


def test_failure_prediction(api_client):

    client, predictor, _ = api_client

    predictor.predict.return_value = {
        "prediction": 1,
        "failure_probability": 0.90,
        "classification_threshold": 0.25,
        "model_name": "gradient_boosting_optimized",
    }

    response = client.post(
        "/predict",
        json=VALID_INPUT,
    )

    assert response.status_code == 200
    assert response.json()["prediction"] == 1
    assert response.json()["failure_probability"] == 0.90


@pytest.mark.parametrize(
    "changes, invalid_field",
    [
        ({"type": "X"}, "type"),
        ({"tool_wear": -10}, "tool_wear"),
        ({"air_temperature": -100}, "air_temperature"),
        ({"process_temperature": 0}, "process_temperature"),
        ({"rotational_speed": -100}, "rotational_speed"),
        ({"torque": -5}, "torque"),
        ({"torque": "45.5"}, "torque"),
        ({"torque": True}, "torque"),
        ({"unknown_field": 123}, "unknown_field"),
    ],
)
def test_invalid_input(
    api_client, changes, invalid_field
):

    client, predictor, _ = api_client

    response = client.post(
        "/predict",
        json={**VALID_INPUT, **changes},
    )

    assert response.status_code == 422

    errors = response.json()["detail"]

    assert any(
        error["loc"][-1] == invalid_field
        for error in errors
    )

    predictor.predict.assert_not_called()


@pytest.mark.parametrize("field", list(VALID_INPUT))
def test_missing_feature(api_client, field):

    client, predictor, _ = api_client

    incomplete_input = VALID_INPUT.copy()

    del incomplete_input[field]

    response = client.post(
        "/predict",
        json=incomplete_input,
    )

    assert response.status_code == 422

    assert any(
        error["loc"][-1] == field
        for error in response.json()["detail"]
    )

    predictor.predict.assert_not_called()


def test_model_loaded_once(api_client):

    client, predictor, loader = api_client

    for _ in range(3):

        response = client.post(
            "/predict",
            json=VALID_INPUT,
        )

        assert response.status_code == 200

    loader.assert_called_once()

    assert predictor.predict.call_count == 3


def test_openapi_documentation(api_client):

    client, _, _ = api_client

    response = client.get("/openapi.json")

    assert response.status_code == 200

    schema = response.json()

    assert "/health" in schema["paths"]
    assert "/predict" in schema["paths"]

    examples = schema["components"]["schemas"][
        "PredictionRequest"
    ]["examples"]

    assert len(examples) == 2


def test_swagger_ui(api_client):

    client, _, _ = api_client

    response = client.get("/docs")

    assert response.status_code == 200
    assert "Swagger UI" in response.text

@pytest.mark.parametrize(
    "value",
    ["NaN", "Infinity", "-Infinity", "1e999"],
)
def test_non_finite_input(api_client, value):
    client, predictor, _ = api_client

    payload = (
        '{"type":"L",'
        '"air_temperature":300.5,'
        '"process_temperature":310.2,'
        '"rotational_speed":1500,'
        f'"torque":{value},'
        '"tool_wear":120}'
    )

    response = client.post(
        "/predict",
        content=payload,
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422

    errors = response.json()["detail"]

    assert len(errors) == 1
    assert errors[0]["type"] == "finite_number"
    assert errors[0]["loc"] == ["body", "torque"]
    assert errors[0]["msg"] == "Input should be a finite number"

    predictor.predict.assert_not_called()
