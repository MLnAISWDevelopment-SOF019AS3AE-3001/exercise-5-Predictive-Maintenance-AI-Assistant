"""Illustrative educational priority rules, not validated industrial safety thresholds.

These bands prioritize maintenance review; they do not replace the trained
model's classification threshold or establish that a machine is safe.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, validate_call


FailureProbability = Annotated[
    float, Field(strict=True, ge=0, le=1, allow_inf_nan=False)
]
MaintenancePriority = Literal["LOW", "MODERATE", "HIGH", "CRITICAL"]

EDUCATIONAL_NOTICE = (
    "These priority bands are illustrative educational rules, not scientifically "
    "validated industrial safety thresholds. They do not establish machine safety "
    "or predict an exact failure time."
)


class MaintenancePriorityResponse(BaseModel):
    """Validated result of applying educational maintenance priority bands."""

    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)

    failure_probability: FailureProbability
    priority: MaintenancePriority
    recommended_action: str
    inspection_recommended: bool
    explanation: str


@validate_call(config=ConfigDict(strict=True))
def calculate_maintenance_priority(
    failure_probability: FailureProbability,
) -> MaintenancePriorityResponse:
    """Assign a priority to a finite model-reported probability in [0, 1].

    Reject invalid types, non-finite numbers, out-of-range values, missing
    arguments and unexpected arguments before calculating a priority.
    This function does not call the model or verify a probability's provenance;
    callers must supply an actual model result for a machine assessment.
    """
    if failure_probability < 0.10:
        priority = "LOW"
        action = "Continue routine monitoring."
        band = "below 0.10"
    elif failure_probability < 0.25:
        priority = "MODERATE"
        action = "Review operating conditions and increase monitoring."
        band = "0.10 to below 0.25"
    elif failure_probability < 0.75:
        priority = "HIGH"
        action = "Arrange a maintenance inspection."
        band = "0.25 to below 0.75"
    else:
        priority = "CRITICAL"
        action = "Request prompt assessment by a qualified maintenance technician."
        band = "0.75 to 1.00"

    return MaintenancePriorityResponse(
        failure_probability=failure_probability,
        priority=priority,
        recommended_action=action,
        inspection_recommended=priority in ("HIGH", "CRITICAL"),
        explanation=f"The supplied failure probability is {band}. {EDUCATIONAL_NOTICE}",
    )
