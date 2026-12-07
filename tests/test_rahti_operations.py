"""Prepared operational scripts are tested without contacting Rahti or Aitta."""

import copy
import json
from pathlib import Path
import sys

import pytest
import yaml

from scripts import deploy_rahti as deploy
from scripts import verify_rahti as verify

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("value,expected", [("500m", 0.5), ("1Gi", 1024**3), ("512Mi", 512*1024**2), ("4", 4)])
def test_quota_quantities(value, expected):
    assert deploy.quantity(value) == expected


def test_quota_failure_reports_resource():
    with pytest.raises(RuntimeError, match="Insufficient quota limits.cpu"):
        deploy.check_quota({"hard": {"limits.cpu": "4"}, "used": {"limits.cpu": "3750m"}}, {"limits.cpu": 0.5})
    deploy.check_quota({"hard": {"limits.cpu": "4"}, "used": {"limits.cpu": "3500m"}}, {"limits.cpu": 0.5})


@pytest.mark.parametrize("reference", ["registry:5000/ns/app:latest", "registry:5000/ns/app@sha256:old", "registry:5000/ns/app"])
def test_digest_reference_preserves_registry_port(reference):
    assert deploy.image_reference(reference, "sha256:new") == "registry:5000/ns/app@sha256:new"


def test_trigger_suspension_preserves_settings():
    original = {"metadata": {"annotations": {deploy.TRIGGER: json.dumps([{"from": {"name": "x:latest"}, "fieldPath": "path"}])}}}
    before = copy.deepcopy(original)
    paused = json.loads(deploy.paused_triggers(original))
    assert paused[0]["paused"] is True and paused[0]["fieldPath"] == "path"
    assert original == before


def infrastructure():
    docs = list(yaml.safe_load_all((ROOT / "openshift/buildconfigs.yaml").read_text()))
    resources = {("bc", d["metadata"]["name"]): d for d in docs if d["kind"] == "BuildConfig"}
    for role in ("mcp", "agent"):
        d = yaml.safe_load((ROOT / f"openshift/deployment-{role}.yaml").read_text())
        d["status"] = {"readyReplicas": 1}
        resources["deployment", d["metadata"]["name"]] = d
        resources["service", d["metadata"]["name"]] = {}
        resources["istag", d["metadata"]["name"] + ":latest"] = {}
    return resources


@pytest.mark.parametrize("base,allowed", [
    ("https://aitta-api.csc.fi/openai/v1", True),
    ("https://openrouter.ai/api/v1", True),
    ("https://example.invalid/openai/v1", False),
])
def test_preflight_is_read_only(monkeypatch, base, allowed):
    resources = infrastructure()
    env = resources["deployment", "exercise-5-agent"]["spec"]["template"]["spec"]["containers"][0]["env"]
    next(entry for entry in env if entry["name"] == "AITTA_BASE_URL")["value"] = base
    calls = []
    def fake(*args, obj=False):
        calls.append(args)
        if args == ("whoami", "--show-server"):
            return deploy.SERVER
        if args[:2] == ("auth", "can-i"):
            return "yes"
        if args[:2] == ("get", "pods"):
            role = args[3].split("=")[-1].split("-")[-1]
            return {"items": [{"status": {"containerStatuses": [{"name": role, "ready": True, "imageID": "registry:5000/ns/image@sha256:old"}]}}]}
        if obj and args[:1] == ("get",) and len(args) == 5:
            return resources[args[1], args[2]]
        if obj:
            return {"items": []}
        return "secret/existing-reference"
    monkeypatch.setattr(deploy, "oc", fake)
    if not allowed:
        with pytest.raises(RuntimeError, match="Unexpected chat provider"):
            deploy.preflight()
        assert all(c[0] in ("whoami", "auth", "get") for c in calls)
        return
    snapshot = deploy.preflight()
    assert set(snapshot["services"]) == set(deploy.SERVICES)
    assert all(c[0] in ("whoami", "auth", "get") for c in calls)
    assert "secretKeyRef" not in json.dumps(snapshot)  # snapshots contain no deployment env


@pytest.mark.parametrize("revision_source", ["annotation", "spec"])
def test_deploy_orders_mcp_before_agent_and_saves_snapshot(monkeypatch, tmp_path, revision_source):
    resources = infrastructure()
    snapshot = {"server": deploy.SERVER, "namespace": deploy.NAMESPACE, "services": {}}
    for name in deploy.SERVICES:
        snapshot["services"][name] = {"image": "old@sha256:old", "container": name.split("-")[-1], "build_source": {}, "build_triggers": []}
    calls = []
    commit = "a" * 40
    def fake_oc(*args, **kwargs):
        calls.append(args)
        return "build/" + args[1] + "-1" if args[0] == "start-build" else ""
    def fake_get(kind, name):
        if kind == "build":
            return {"metadata": {"annotations": {"openshift.io/build.commit.id": commit} if revision_source == "annotation" else {}},
                    "spec": {"revision": {"git": {"commit": commit}}},
                    "status": {"output": {"to": {"imageDigest": "sha256:new"}}}}
        if kind == "istag":
            return {"image": {"metadata": {"name": "sha256:new"}, "dockerImageMetadata": {"Architecture": "amd64"}, "dockerImageReference": "registry:5000/ns/app:latest"}}
        return resources[kind, name]
    monkeypatch.setattr(deploy, "oc", fake_oc)
    monkeypatch.setattr(deploy, "get", fake_get)
    monkeypatch.setattr(deploy, "patch", lambda *a: calls.append(("patch", *a)))
    path = tmp_path / "snapshot"
    deploy.deploy(commit, snapshot, path)
    assert json.loads((path / "rollback.json").read_text()) == snapshot
    assert [c[1] for c in calls if c[0] == "start-build"] == list(deploy.SERVICES)
    assert all("predictive-maintenance-model" not in str(c) for c in calls)
    compile(deploy.MCP_DISCOVERY_CODE, "mcp-discovery", "exec")


def test_missing_confirmation_stops_before_api_access(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["deploy_rahti.py", "--execute"])
    monkeypatch.setattr(deploy, "oc", lambda *a, **k: pytest.fail("No API access permitted"))
    with pytest.raises(SystemExit) as exc:
        deploy.main()
    assert exc.value.code == 2


@pytest.mark.parametrize("failure", ["commit", "architecture", "digest"])
def test_unverified_build_never_reaches_rollout(monkeypatch, tmp_path, failure):
    commit = "a" * 40
    calls = []
    monkeypatch.setattr(deploy, "suspend", lambda name: None)
    monkeypatch.setattr(deploy, "patch", lambda *a: None)
    monkeypatch.setattr(deploy, "oc", lambda *a: calls.append(a) or "build/mcp-1")
    def fake_get(kind, name):
        if kind == "build":
            return {"metadata": {"annotations": {"openshift.io/build.commit.id": "b"*40 if failure == "commit" else commit}},
                    "status": {"output": {"to": {"imageDigest": "sha256:new"}}}}
        return {"image": {"metadata": {"name": "sha256:wrong" if failure == "digest" else "sha256:new"},
            "dockerImageMetadata": {"Architecture": "arm64" if failure == "architecture" else "amd64"},
            "dockerImageReference": "registry:5000/ns/app:latest"}}
    monkeypatch.setattr(deploy, "get", fake_get)
    with pytest.raises(RuntimeError):
        deploy.deploy(commit, {}, tmp_path / "snapshot")
    assert not any(c[0] == "set" for c in calls)
    assert len([c for c in calls if c[0] == "start-build"]) == 1


def assessment():
    from model_service.schemas import PredictionResponse
    from mcp_server.calculate_maintenance_priority import calculate_maintenance_priority
    from api.guardrails import render_assessment
    probability = 0.002121342094124959
    prediction = {"prediction": 0, "failure_probability": probability, "classification_threshold": 0.25, "model_name": "gradient_boosting_optimized"}
    maintenance = calculate_maintenance_priority(probability)
    return {"answer": render_assessment(PredictionResponse(**prediction), maintenance), "mode": "estimate", "trace": [
        {"tool": "predict_machine_failure", "arguments": verify.NORMAL, "result": json.dumps(prediction), "is_error": False},
        {"tool": "calculate_maintenance_priority", "arguments": {"failure_probability": probability}, "result": maintenance.model_dump_json(), "is_error": False},
    ]}


def test_live_result_checker_accepts_grounded_trace():
    verify.check_assessment(assessment(), (0, 0.002121342094124959), "LOW")


@pytest.mark.parametrize("change", ["probability", "order", "error", "classification", "answer", "model"])
def test_live_result_checker_rejects_bad_trace(change):
    body = assessment()
    if change == "probability":
        body["trace"][1]["arguments"]["failure_probability"] = 0.9
    elif change == "order":
        body["trace"].reverse()
    elif change == "error":
        body["trace"][0]["is_error"] = True
    elif change in ("classification", "model"):
        predicted = json.loads(body["trace"][0]["result"])
        predicted["prediction" if change == "classification" else "model_name"] = True if change == "classification" else "fake"
        body["trace"][0]["result"] = json.dumps(predicted)
    else:
        body["answer"] = "fabricated answer"
    with pytest.raises(ValueError):
        verify.check_assessment(body, (0, 0.002121342094124959), "LOW")


def test_manifest_changes_are_minimal():
    docs = list(yaml.safe_load_all((ROOT / "openshift/buildconfigs.yaml").read_text()))
    for bc in (d for d in docs if d["kind"] == "BuildConfig"):
        assert bc["spec"]["source"]["git"]["uri"] == deploy.REPO
        assert bc["spec"]["source"]["git"]["ref"] == {
            "exercise-5-mcp": "feature/agent-enhancements",
            "exercise-5-agent": "main",
            "exercise-5-web": "feature/frontend",
        }[bc["metadata"]["name"]]
        assert bc["metadata"]["namespace"] == deploy.NAMESPACE
    policy = yaml.safe_load((ROOT / "model_service/k8s/networkpolicy.yaml").read_text())
    source = policy["spec"]["ingress"][0]["from"]
    assert len(source) == 1 and set(source[0]) == {"namespaceSelector", "podSelector"}


def test_rollback_restores_images_without_builds_or_unpausing(monkeypatch):
    calls = []
    snapshot = {"namespace": deploy.NAMESPACE, "server": deploy.SERVER, "services": {
        name: {"image": "registry:5000/ns/old@sha256:old", "container": name.split("-")[-1], "build_source": {"git": {"ref": "old"}}}
        for name in deploy.SERVICES
    }}
    monkeypatch.setattr(deploy, "suspend", lambda name: calls.append(("suspend", name)))
    monkeypatch.setattr(deploy, "patch", lambda *a: calls.append(("patch", *a)))
    monkeypatch.setattr(deploy, "oc", lambda *a: calls.append(a))
    deploy.rollback(snapshot)
    assert [c[1] for c in calls if c[0] == "suspend"] == list(reversed(deploy.SERVICES))
    assert not any(c[0] == "start-build" for c in calls)
    assert all("triggers" not in str(c) for c in calls if c[0] == "patch")


@pytest.mark.parametrize("base", ["https://aitta-api.csc.fi/openai/v1", "https://openrouter.ai/api/v1"])
def test_live_verifier_redacts_credentials_and_limits_requests(monkeypatch, capsys, base):
    import io
    from mcp_server.calculate_maintenance_priority import calculate_maintenance_priority
    from api.guardrails import render_assessment
    from model_service.schemas import PredictionResponse
    password, key = "fixture-password-only", "fixture-api-key-only"
    monkeypatch.setenv("COURSE_PASSWORD", password)
    monkeypatch.setenv("AITTA_API_KEY", key)
    monkeypatch.setenv("AITTA_BASE_URL", base)
    requests = []
    class Response(io.BytesIO):
        status = 200
    def urlopen(req, timeout):
        requests.append(req)
        if req.data is None:
            return Response(b'{"status":"ok"}')
        payload = json.loads(req.data)
        if not req.get_header("X-course-password"):
            import urllib.error
            raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, io.BytesIO(b'{}'))
        question = payload["question"]
        if question == "torque 45.5 Nm":
            body = {"answer": "missing measurements", "mode": "estimate", "trace": []}
        elif question == "Write a cat poem":
            body = {"answer": "I can help with predictive maintenance", "mode": "estimate", "trace": []}
        elif payload.get("mode") == "model-alone":
            body = {"answer": "cannot assess", "mode": "model-alone", "trace": []}
        else:
            high = question.startswith("{") and json.loads(question)["torque"] == 65
            probability = 0.9999998230512919 if high else 0.002121342094124959
            p = {"prediction": int(high), "failure_probability": probability, "classification_threshold": 0.25, "model_name": "gradient_boosting_optimized"}
            m = calculate_maintenance_priority(probability).model_dump()
            answer = render_assessment(PredictionResponse(**p), calculate_maintenance_priority(probability))
            p["_unexpected_echo"] = password + " " + key
            body = {"answer": answer, "mode": "estimate", "trace": [
                {"tool": "predict_machine_failure", "arguments": verify.HIGH if high else verify.NORMAL, "result": json.dumps(p), "is_error": False},
                {"tool": "calculate_maintenance_priority", "arguments": {"failure_probability": probability}, "result": json.dumps(m), "is_error": False},
            ]}
        return Response(json.dumps(body).encode())
    monkeypatch.setattr(verify.urllib.request, "urlopen", urlopen)
    verify.in_pod()
    printed = capsys.readouterr().out
    assert password not in printed and key not in printed and "[REDACTED]" in printed
    assert len(requests) == 8
