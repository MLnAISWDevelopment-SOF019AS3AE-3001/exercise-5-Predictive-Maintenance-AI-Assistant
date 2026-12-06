"""Send machine measurements to the model."""

from __future__ import annotations

import os
from typing import Any

import httpx
from pydantic import ValidationError

from model_service.schemas import PredictionRequest, PredictionResponse

HTTP_TIMEOUT = httpx.Timeout(30.0)
PREDICT_PATH = "/predict"

TOOL_DESCRIPTION = (
    "Predict machine failure using the deployed trained model. "
    "Requires product type L/M/H, air and process temperatures in Kelvin, "
    "rotational speed in RPM, torque in Nm, and tool wear in minutes. "
    "Ask the user for missing values; never invent inputs or predictions. "
    "The result is an educational model estimate, not a guaranteed outcome."
)

# Use the same input rules as Samir's model.
INPUT_SCHEMA: dict[str, Any] = PredictionRequest.model_json_schema()


def call_model_service(measurements: dict[str, Any]) -> dict[str, Any]:
    """Check the measurements and get the model prediction."""
    payload = PredictionRequest.model_validate(measurements).model_dump()
    base_url = os.environ.get(
        "MODEL_API_URL", "http://127.0.0.1:8005"
    ).rstrip("/")

    try:
        with httpx.Client(timeout=HTTP_TIMEOUT) as client:
            response = client.post(base_url + PREDICT_PATH, json=payload)
            response.raise_for_status()
    except httpx.TimeoutException as exc:
        raise RuntimeError(
            "The model service timed out. No prediction is available."
        ) from exc
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 422:
            raise ValueError(
                "The model API rejected the machine parameters."
            ) from exc
        raise RuntimeError(
            f"The model API returned HTTP {exc.response.status_code}. "
            "No prediction is available."
        ) from exc
    except httpx.RequestError as exc:
        raise RuntimeError(
            "Cannot reach the model service. No prediction is available."
        ) from exc

    try:
        return PredictionResponse.model_validate(
            response.json(), strict=True
        ).model_dump()
    except (ValueError, ValidationError) as exc:
        raise RuntimeError(
            "The model service returned an invalid prediction response."
        ) from exc