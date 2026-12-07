"""Limited live checks inside the existing agent pod; credentials never leave it.

Default action prints help. --execute-live authorizes three provider-backed assessments
(normal, high-risk, history). Other cases do not invoke LLM inference.
Run only after authorized deployment and model connectivity verification.
"""

import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import time
import urllib.error
import urllib.request

SERVER = "https://api.2.rahti.csc.fi:6443"
NS = "ml-ai-niroj-104"
NORMAL = dict(type="L", air_temperature=300.5, process_temperature=310.2,
              rotational_speed=1500, torque=45.5, tool_wear=120)
HIGH = dict(type="L", air_temperature=303.5, process_temperature=310.0,
            rotational_speed=1300, torque=65.0, tool_wear=240)


def check_assessment(body, expected, priority):
    from model_service.schemas import PredictionResponse
    from mcp_server.calculate_maintenance_priority import MaintenancePriorityResponse, calculate_maintenance_priority
    from api.guardrails import render_assessment
    if set(body) != {"answer", "mode", "trace"} or body["mode"] != "estimate":
        raise ValueError("Agent response contract mismatch")
    trace = body["trace"]
    if [step["tool"] for step in trace] != ["predict_machine_failure", "calculate_maintenance_priority"]:
        raise ValueError("Expected exactly prediction then maintenance")
    if any(step["is_error"] for step in trace):
        raise ValueError("Tool failure; inspect sanitized evidence")
    predicted, maintenance = json.loads(trace[0]["result"]), json.loads(trace[1]["result"])
    validated_prediction = PredictionResponse.model_validate(predicted, strict=True)
    validated_maintenance = MaintenancePriorityResponse.model_validate(maintenance)
    if (type(predicted["prediction"]) is not int or predicted["prediction"] != expected[0]
            or not math.isclose(predicted["failure_probability"], expected[1], rel_tol=1e-8, abs_tol=1e-10)):
        raise ValueError("Unexpected trained model result")
    probability = predicted["failure_probability"]
    if predicted["model_name"] != "gradient_boosting_optimized" or predicted["classification_threshold"] != 0.25:
        raise ValueError("Unexpected model identity or threshold")
    if trace[1]["arguments"] != {"failure_probability": probability} or maintenance["failure_probability"] != probability:
        raise ValueError("Probability provenance mismatch")
    if maintenance["priority"] != priority or str(probability) not in body["answer"] or priority not in body["answer"]:
        raise ValueError("Grounded response mismatch")
    if "synthetic" not in body["answer"] or "educational" not in body["answer"]:
        raise ValueError("Educational limitations missing")
    if validated_maintenance != calculate_maintenance_priority(probability):
        raise ValueError("Maintenance recommendation does not match educational rules")
    if body["answer"] != render_assessment(validated_prediction, validated_maintenance):
        raise ValueError("Final answer differs from validated deterministic rendering")


def in_pod():
    password = os.environ.get("COURSE_PASSWORD", "").strip()
    if not password or not os.environ.get("AITTA_API_KEY", "").strip():
        raise RuntimeError("Required agent credentials are not configured")
    if os.environ.get("AITTA_BASE_URL", "").rstrip("/") not in {
        "https://aitta-api.csc.fi/openai/v1", "https://openrouter.ai/api/v1",
    }:
        raise RuntimeError("Refuse live verification against an unexpected LLM endpoint")
    evidence = []
    def request(label, payload=None, authenticated=True):
        headers = {"Content-Type": "application/json"}
        if authenticated:
            headers["X-Course-Password"] = password
        path = "/health" if payload is None else "/chat/query"
        req = urllib.request.Request("http://127.0.0.1:8000" + path,
            data=None if payload is None else json.dumps(payload).encode(), headers=headers)
        started = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=620) as response:
                status, body = response.status, json.load(response)
        except urllib.error.HTTPError as error:
            status, body = error.code, json.loads(error.read())
        # Never serialize headers or environment; redact credentials even if echoed unexpectedly.
        record = json.dumps({"case": label, "status": status, "latency_seconds": round(time.monotonic() - started, 3), "response": body})
        for secret in (password, os.environ.get("AITTA_API_KEY", "").strip()):
            record = record.replace(secret, "[REDACTED]")
        print(record, flush=True)
        evidence.append(label)
        return status, body
    assert request("health")[0] == 200
    assert request("unauthorized", {"question": "Explain maintenance"}, False)[0] == 401
    for label, inputs, expected, priority in [
        ("normal", NORMAL, (0, 0.002121342094124959), "LOW"),
        ("high-risk", HIGH, (1, 0.9999998230512919), "CRITICAL"),
    ]:
        status, body = request(label, {"question": json.dumps(inputs), "mode": "estimate"})
        assert status == 200
        check_assessment(body, expected, priority)
        assert body["trace"][0]["arguments"] == inputs
    status, body = request("history", {
        "question": "Rotational speed 1500 RPM, torque 45.5 Nm, tool wear 120 minutes",
        "history": [{"role": "user", "content": "type L, air temperature 300.5 K, process temperature 310.2 K"}],
    })
    assert status == 200
    check_assessment(body, (0, 0.002121342094124959), "LOW")
    assert body["trace"][0]["arguments"] == NORMAL
    for label, payload, expected in [
        ("missing", {"question": "torque 45.5 Nm"}, "missing measurements"),
        ("out-of-scope", {"question": "Write a cat poem"}, "I can help with predictive maintenance"),
        ("model-alone", {"question": json.dumps(NORMAL), "mode": "model-alone"}, "cannot assess"),
    ]:
        status, body = request(label, payload)
        assert status == 200 and not body["trace"] and expected in body["answer"]
    print(json.dumps({"passed_cases": evidence}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute-live", action="store_true")
    parser.add_argument("--in-pod", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.in_pod:
        in_pod()
    elif args.execute_live:
        def oc(*parts):
            return subprocess.check_output(["oc", "--server=" + SERVER, "-n", NS, *parts], text=True).strip()
        if oc("auth", "can-i", "create", "pods/exec") != "yes":
            raise SystemExit("No pod-exec permission; use the authorized teammate account")
        oc("rollout", "status", "deployment/exercise-5-agent", "--timeout=120s")
        process = subprocess.run(["oc", "--server=" + SERVER, "-n", NS, "exec", "-i", "deployment/exercise-5-agent", "-c", "agent", "--", "python", "-", "--in-pod"],
                                 input=Path(__file__).read_text(), text=True)
        raise SystemExit(process.returncode)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
