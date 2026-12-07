"""Conservative input collection and deterministic, grounded response paths."""

import json
import re

from pydantic import ValidationError

from model_service.schemas import PredictionRequest, PredictionResponse
from mcp_server.calculate_maintenance_priority import MaintenancePriorityResponse

LIMITATIONS = (
    "This is an educational estimate from a model trained on synthetic AI4I data. "
    "Its probability is not a calibrated real-world failure risk. It cannot establish "
    "machine safety, predict an exact failure time or estimate remaining useful life."
)
CLARIFY = (
    "Please supply all six measurements with clear units: type (L/M/H), air temperature "
    "(K), process temperature (K), rotational speed (RPM), torque (Nm), and tool wear "
    "(minutes). You can use JSON with the API field names, or for example: type L, "
    "air temperature 300.5 K, process temperature 310.2 K, rotational speed 1500 RPM, "
    "torque 45.5 Nm, tool wear 120 minutes. I cannot guess missing values or units."
)
DECLINE = "I can help with predictive maintenance, machine measurements and this educational failure model. Please ask about those topics."


def extract_measurements(question: str) -> dict | None:
    """Extract a partial JSON object or a fully consumed measurement list.

    Natural language supports field labels, optional ':'/'=', and explicit units.
    Other prose, duplicate fields and implicit unit conversions require clarification.
    """
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate measurement")
            result[key] = value
        return result

    text = question.strip()
    if text.startswith("{"):
        return validate_partial(json.loads(text, object_pairs_hook=unique_pairs))
    text = re.sub(r"^(?:please\s+)?(?:assess|predict|evaluate)(?:\s+this\s+machine)?\s*:?\s*", "", text, flags=re.I)
    patterns = {
        "type": r"(?:(?:product|machine)\s+)?type\s*(?:is\s+|[:=]\s*)?(L|M|H)",
        "air_temperature": r"air[ _]temperature\s*(?:is\s+|[:=]\s*)?({number})\s*(?:K|Kelvin)",
        "process_temperature": r"process[ _]temperature\s*(?:is\s+|[:=]\s*)?({number})\s*(?:K|Kelvin)",
        "rotational_speed": r"rotational[ _]speed\s*(?:is\s+|[:=]\s*)?({number})\s*RPM",
        "torque": r"torque\s*(?:is\s+|[:=]\s*)?({number})\s*(?:Nm|N\s*\*?\s*m)",
        "tool_wear": r"tool[ _]wear\s*(?:is\s+|[:=]\s*)?({number})\s*(?:minutes|min)",
    }
    number = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
    values = {}
    for key, pattern in patterns.items():
        matches = list(re.finditer(pattern.replace("{number}", number) + r"(?=$|[\s,;.])", text, re.I))
        if len(matches) > 1:
            raise ValueError("Duplicate measurement")
        if matches:
            match = matches[0]
            values[key] = match.group(1).upper() if key == "type" else float(match.group(1))
            text = text[:match.start()] + " " + text[match.end():]
    text = re.sub(r"\band\b", " ", text, flags=re.I)
    if text.strip(" ,;.\n\t") or not values:
        return None
    return validate_partial(values)


def validate_partial(values: dict) -> dict:
    """Reuse model validation; tolerate only errors for fields not supplied yet."""
    try:
        PredictionRequest.model_validate(values)
    except ValidationError as exc:
        if any(error["type"] != "missing" for error in exc.errors()):
            raise
    return values


def collect_measurements(question: str) -> PredictionRequest | None:
    """Backward-compatible single-message collection."""
    values = extract_measurements(question)
    return PredictionRequest.model_validate(values) if values is not None and len(values) == 6 else None


MEASUREMENT_LABELS = {
    "type": "type (L/M/H)", "air_temperature": "air temperature (K)",
    "process_temperature": "process temperature (K)", "rotational_speed": "rotational speed (RPM)",
    "torque": "torque (Nm)", "tool_wear": "tool wear (minutes)",
}


def collect_conversation(question: str, user_history: list[str]) -> tuple[PredictionRequest | None, str | None]:
    """Combine explicit user fields within one assessment, never historical predictions.

    Conflicts require a Correction: message. New machine assessment: starts a fresh
    collection. Unrecognized machine identifiers require a fresh, explicit assessment.
    Raw historical prose and assistant messages are never passed to the LLM.
    """
    current = question.strip()
    trigger = re.match(r"^(?:new machine(?: assessment)?|correction|correct|update)\s*:", current, re.I)
    if extract_measurements(current) is None and not trigger:
        # A general/unrelated current question must not accidentally assess historical data.
        if not re.fullmatch(r"(?:please )?(?:assess|predict|evaluate)(?: this machine)?[.!]?", current, re.I):
            return None, None
    values = {}
    conflicts = set()
    ambiguous = False
    for raw in [*user_history, question]:
        text = raw.strip()
        new = re.match(r"^new machine(?: assessment)?\s*:\s*", text, re.I)
        correction = re.match(r"^(?:correction|correct|update)\s*:\s*", text, re.I)
        if new:
            values, conflicts, ambiguous = {}, set(), False
            text = text[new.end():]
        elif correction:
            text = text[correction.end():]
        # A machine label/identity is not the model's product type. Never merge across it.
        if re.search(r"\b(?:another|different|second|new) machine\b|\bmachine\s+(?!type\b|assessment\b)[A-Z0-9]+\b", text, re.I):
            ambiguous = True
            continue
        try:
            supplied = extract_measurements(text)
        except ValueError:
            ambiguous = True
            continue
        if supplied is None:
            if re.match(r"^(?:what|how|why|explain)\b", text, re.I) and not re.search(r"\d", text):
                continue
            if re.search(r"air[ _]temperature|process[ _]temperature|rotational[ _]speed|torque|tool[ _]wear|\btype\b", text, re.I):
                ambiguous = True
            continue
        for key, value in supplied.items():
            if correction:
                conflicts.discard(key)
            elif key in values and values[key] != value:
                conflicts.add(key)
            values[key] = value
    if ambiguous:
        return None, "Measurements or machine identity are ambiguous. Start with 'New machine assessment:' and supply clear measurements. " + CLARIFY
    if conflicts:
        return None, "Conflicting measurements: " + ", ".join(MEASUREMENT_LABELS[key] for key in sorted(conflicts)) + ". Confirm the intended values using 'Correction:'."
    missing = [label for key, label in MEASUREMENT_LABELS.items() if key not in values]
    if missing:
        return None, "Please provide the missing measurements: " + ", ".join(missing) + ". I cannot guess values or units."
    return PredictionRequest.model_validate(values), None


def general_response(question: str) -> str:
    """Bounded explanations never echo user/LLM text as a machine assessment."""
    text = question.lower()
    if re.match(r"(?:what|how|why|explain)\b", text.lstrip()):
        definitions = {
            "torque": "Torque is rotational force, supplied in Newton-metres (Nm).",
            "temperature": "Supply air and process temperatures in Kelvin (K); clarify other units before assessment.",
            "tool wear": "Tool wear is the tool's accumulated operating time in minutes for this model.",
            "rotational speed": "Rotational speed is supplied in revolutions per minute (RPM).",
        }
        for topic, explanation in definitions.items():
            if topic in text:
                return explanation + " " + LIMITATIONS
    if any(term in text for term in ("air temperature", "air_temperature", "torque", "tool wear", "tool_wear", "rpm", "assess", "predict my", "my machine")):
        return CLARIFY
    if any(term in text for term in ("maintenance", "failure model", "synthetic", "ai4i", "remaining useful life", "failure time", "classification threshold", "failure probability")):
        return (
            "Predictive maintenance uses machine measurements to support maintenance review. "
            "This model needs product type, air and process temperatures, rotational speed, "
            "torque and tool wear. Model classification uses the returned decision threshold; "
            "maintenance priority uses separate illustrative educational bands. " + LIMITATIONS
        )
    return DECLINE


def render_assessment(
    prediction: PredictionResponse, maintenance: MaintenancePriorityResponse,
) -> str:
    """Render only validated result fields, never unrestricted generated prose."""
    label = "normal" if prediction.prediction == 0 else "failure-related"
    return (
        f"Model classification: {label} ({prediction.prediction}). "
        f"Model-estimated failure probability: {prediction.failure_probability!r}. "
        f"Returned classification threshold: {prediction.classification_threshold!r}. "
        f"Maintenance priority: {maintenance.priority}. {maintenance.recommended_action} "
        f"Inspection recommended: {'yes' if maintenance.inspection_recommended else 'no'}. "
        + maintenance.explanation + " " + LIMITATIONS
    )
