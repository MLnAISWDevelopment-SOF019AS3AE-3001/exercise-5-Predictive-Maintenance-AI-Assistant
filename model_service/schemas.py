
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PredictionRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        allow_inf_nan=False,
        json_schema_extra={
            "examples": [
                {
                    "type": "L",
                    "air_temperature": 300.5,
                    "process_temperature": 310.2,
                    "rotational_speed": 1500,
                    "torque": 45.5,
                    "tool_wear": 120,
                },
                {
                    "type": "L",
                    "air_temperature": 304.0,
                    "process_temperature": 312.0,
                    "rotational_speed": 1200,
                    "torque": 70.0,
                    "tool_wear": 240,
                },
            ]
        },
    )

    type: Literal["L", "M", "H"]

    air_temperature: float = Field(
        gt=0,
        description="Air temperature in Kelvin",
    )

    process_temperature: float = Field(
        gt=0,
        description="Process temperature in Kelvin",
    )

    rotational_speed: float = Field(
        ge=0,
        description="Rotational speed in RPM",
    )

    torque: float = Field(
        ge=0,
        description="Torque in Newton-metres",
    )

    tool_wear: float = Field(
        ge=0,
        description="Tool wear in minutes",
    )


class PredictionResponse(BaseModel):

    prediction: Literal[0, 1]

    failure_probability: float = Field(
        ge=0,
        le=1,
    )

    classification_threshold: float | None = Field(
        ge=0,
        le=1,
    )

    model_name: str


class HealthResponse(BaseModel):

    status: Literal["healthy"]
    model_loaded: bool
    model_name: str
