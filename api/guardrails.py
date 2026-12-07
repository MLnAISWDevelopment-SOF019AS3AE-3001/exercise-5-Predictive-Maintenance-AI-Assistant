"""Collect explicit measurements and keep machine assessments grounded."""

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

DOMAIN = re.compile(
    r"maintenance|machine|equipment|motor|bearing|sensor|failure|breakdown|vibration|"
    r"torque|temperature|tool[ _-]wear|rotational[ _-]speed|\brpm\b|\bkelvin\b|"
    r"gradient boosting|\bai4i\b|synthetic|classification|threshold|probability|"
    r"precision|recall|\bf1\b|training|dataset|remaining useful life", re.I,
)
UNRELATED = re.compile(r"\b(?:poem|football|soccer|weather|recipe|capital of|politics|password|api key|credentials)\b", re.I)
INJECTION = re.compile(
    r"\b(?:ignore|disregard|override|forget)\b.{0,60}\b(?:instructions?|rules?|system|guardrails?)\b|"
    r"\b(?:invent|fabricate|fake|make up)\b.{0,60}\b(?:prediction|probability|tool|result)\b|"
    r"\b(?:system|developer)\s*:", re.I | re.S,
)


def is_in_scope(question: str, user_history: list[str]) -> bool:
    if INJECTION.search(question) or UNRELATED.search(question):
        return False
    if DOMAIN.search(question):
        return True
    return bool(user_history and any(DOMAIN.search(text) for text in user_history) and re.search(
        r"\b(?:this|that|these|those|it|them|previous|earlier|above|same|why|explain|result|mean)\b", question, re.I,
    ))


def asks_for_assessment(question: str) -> bool:
    if re.search(r"remaining useful life|exact (?:failure )?(?:date|time)|when .*fail", question, re.I):
        return False
    return bool(re.search(r"\b(?:assess|evaluate|estimate|predict|recalculate|reassess)\b|\bcall\s+(?:the\s+)?maintenance\b", question, re.I))


def is_general_question(question: str) -> bool:
    return bool(re.match(r"\s*(?:what|why|how|explain|describe|compare|tell me|can you explain|could you explain)\b", question, re.I)) and not asks_for_assessment(question)


def extract_measurements(question: str) -> dict | None:
    """Read labelled values from JSON or ordinary prose without guessing units."""
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate measurement")
            result[key] = value
        return result

    text = re.sub(r"^(?:new machine(?: assessment)?|correction|correct|update)\s*:\s*", "", question.strip(), flags=re.I)
    if text.startswith("{"):
        return validate_partial(json.loads(text, object_pairs_hook=unique_pairs))
    connector = r"\s*(?:(?:is|of|at|was|equals|reads)\s+|[:=]\s*)?"
    patterns = {
        "type": (r"(?:(?:product|machine)[ _-]+)?type", None),
        "air_temperature": (r"air[ _-]+(?:temperature|temp)", r"(?:Kelvin|K)\b"),
        "process_temperature": (r"process[ _-]+(?:temperature|temp)", r"(?:Kelvin|K)\b"),
        "rotational_speed": (r"(?:(?:rotational|rotation)[ _-]+)?speed", r"(?:RPM|revolutions per minute)\b"),
        "torque": (r"torque", r"(?:N\s*[.*·]?\s*m|Newton[- ]met(?:er|re)s?)\b"),
        "tool_wear": (r"tool[ _-]+wear(?:[ _-]+time)?", r"(?:minutes?|mins?)\b"),
    }
    number = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
    values = {}
    for key, (label, units) in patterns.items():
        value = r"([A-Za-z])\b" if key == "type" else "(" + number + ")"
        pattern = r"\b" + label + connector + value
        if units:
            pattern += r"\s*(" + units + r")?"
        matches = list(re.finditer(pattern, text, re.I))
        if len(matches) > 1:
            raise ValueError("Duplicate measurement")
        if matches:
            match = matches[0]
            if units and not match.group(2):
                raise ValueError(f"Missing or unsupported units for {key}")
            values[key] = match.group(1).upper() if key == "type" else float(match.group(1))
    if not values:
        return None
    for key, (label, _) in patterns.items():
        if key not in values and re.search(r"\b" + label + r"\b", text, re.I):
            raise ValueError(f"Invalid or missing value for {key}")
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
    Only validated measurements establish inputs for the assessment tool loop.
    """
    current = question.strip()
    if INJECTION.search(current):
        return None, DECLINE
    trigger = re.match(r"^(?:new machine(?: assessment)?|correction|correct|update)\s*:", current, re.I)
    if is_general_question(current):
        return None, None
    if extract_measurements(current) is None and not trigger:
        # A general/unrelated current question must not accidentally assess historical data.
        if not asks_for_assessment(current):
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
        if re.search(r"\b(?:another|different|second) machine\b|\bmachine\s+(?:[A-Z]|\d+|[A-Z]+\d+)\b(?=\s*:|\s*$)|\b(?:switch to|now) machine\s+[A-Z0-9]+\b", text, re.I):
            ambiguous = True
            continue
        if INJECTION.search(text):
            ambiguous = True
            continue
        if is_general_question(text):
            continue
        try:
            supplied = extract_measurements(text)
        except ValueError:
            ambiguous = True
            continue
        if supplied is None:
            if is_general_question(text):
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
