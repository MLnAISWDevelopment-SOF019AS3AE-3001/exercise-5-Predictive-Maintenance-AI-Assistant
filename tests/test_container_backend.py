"""Opt-in real Docker tests: RUN_CONTAINER_TESTS=1 python -m pytest ...

Build predictive-agent:phase5-local and predictive-mcp:phase5-local first.
Only uniquely named resources created by this fixture are removed. Existing
containers/images are never changed. All service URLs point to local fixtures.
"""

import asyncio
import json
import os
from pathlib import Path
import subprocess
import time
import uuid

import httpx
import pytest
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client

pytestmark = pytest.mark.skipif(os.getenv("RUN_CONTAINER_TESTS") != "1", reason="Opt-in Docker integration suite")
AGENT_IMAGE = os.getenv("PM_TEST_AGENT_IMAGE", "predictive-agent:phase5-local")
MCP_IMAGE = os.getenv("PM_TEST_MCP_IMAGE", "predictive-mcp:phase5-local")
REAL_IMAGE = os.getenv("PM_TEST_MODEL_IMAGE", "predictive-maintenance-inference:v1-amd64")
ROOT = Path(__file__).resolve().parents[1]
NORMAL = dict(type="L", air_temperature=300.5, process_temperature=310.2,
              rotational_speed=1500, torque=45.5, tool_wear=120)
HIGH = dict(type="L", air_temperature=303.5, process_temperature=310.0,
            rotational_speed=1300, torque=65.0, tool_wear=240)


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, stderr=subprocess.PIPE).strip()


@pytest.fixture(scope="module")
def containers():
    prefix = "pm-phase5-" + uuid.uuid4().hex[:8]
    network = prefix + "-net"
    names = []
    evidence = {"images": {}, "resources": {}, "logs": {}, "versions": {}, "cleanup": False}
    docker("network", "create", network)

    def start(suffix, image, env=None, extra=(), command=(), memory="512m"):
        started = time.monotonic()
        name = prefix + "-" + suffix
        args = ["run", "-d", "--platform", "linux/amd64", "--name", name,
                "--network", network, "--user", "1001234567:0", "--memory", memory,
                "--cpus", "0.5", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                "-p", "127.0.0.1::8000"]
        for key, value in (env or {}).items():
            args.extend(["-e", f"{key}={value}"])
        names.append(name)
        docker(*args, *extra, image, *command)
        port = json.loads(docker("inspect", "--format", '{{json .NetworkSettings.Ports}}', name))["8000/tcp"][0]["HostPort"]
        url = f"http://127.0.0.1:{port}"
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            try:
                if httpx.get(url + "/health", timeout=2).status_code == 200:
                    evidence.setdefault("startup_seconds", {})[name] = round(time.monotonic() - started, 2)
                    evidence.setdefault("environment_names", {})[name] = sorted((env or {}).keys())
                    return name, url
            except httpx.HTTPError:
                pass
            time.sleep(0.2)
        raise AssertionError(f"Container failed health startup: {name}")

    try:
        for image in (AGENT_IMAGE, MCP_IMAGE, REAL_IMAGE):
            evidence["images"][image] = json.loads(docker("image", "inspect", "--format",
                '{"architecture":"{{.Architecture}}","size_bytes":{{.Size}},"user":"{{.Config.User}}"}', image))
        mock, _ = start("mock", AGENT_IMAGE,
            extra=("-v", str(ROOT / "tests/support/mock_backend.py") + ":/tmp/mock_backend.py:ro", "-e", "PYTHONPATH=/app"),
            command=("python", "/tmp/mock_backend.py"), memory="128m")
        def backend(label, model_url):
            mcp_name, mcp_url = start(label + "-mcp", MCP_IMAGE, {"MODEL_API_URL": model_url}, memory="256m")
            _, agent_url = start(label + "-agent", AGENT_IMAGE, {
                "MCP_URL": f"http://{mcp_name}:8000", "AITTA_BASE_URL": f"http://{mock}:8000/openai/v1",
                "AITTA_API_KEY": "local-mock-only", "COURSE_PASSWORD": "local-test-only",
            })
            return agent_url, mcp_url
        mocked = backend("mocked", f"http://{mock}:8000")
        real_model, real_url = start("trained-model", REAL_IMAGE)
        trained = backend("trained", f"http://{real_model}:8000")
        yield {"mocked": mocked, "trained": trained, "real_model": real_url, "evidence": evidence}
    finally:
        for name in names:
            try:
                evidence["resources"][name] = docker("stats", "--no-stream", "--format", "{{json .}}", name)
                logs = subprocess.run(["docker", "logs", "--tail", "30", name],
                                      text=True, capture_output=True, check=True)
                evidence["logs"][name] = logs.stdout + logs.stderr
                evidence["versions"][name] = docker("exec", name, "python", "-m", "pip", "check")
                evidence.setdefault("uids", {})[name] = docker("exec", name, "id")
            except subprocess.CalledProcessError:
                pass
        for name in reversed(names):
            docker("rm", "-f", name)
        docker("network", "rm", network)
        evidence["cleanup"] = True
        Path("/tmp/phase5-container-evidence.json").write_text(json.dumps(evidence, indent=2))


def query(url, question, **kwargs):
    return httpx.post(url + "/chat/query", json={"question": question, **kwargs},
                      headers={"X-Course-Password": "local-test-only"}, timeout=60)


@pytest.mark.parametrize("kind", ["mocked", "trained"])
@pytest.mark.parametrize("measurements", [NORMAL, HIGH])
def test_container_assessments(containers, kind, measurements):
    response = query(containers[kind][0], json.dumps(measurements))
    assert response.status_code == 200
    body = response.json()
    assert [step["tool"] for step in body["trace"]] == ["predict_machine_failure", "calculate_maintenance_priority"]
    assert not any(step["is_error"] for step in body["trace"])
    predicted = json.loads(body["trace"][0]["result"])
    probability = predicted["failure_probability"]
    assert body["trace"][1]["arguments"] == {"failure_probability": probability}
    assert str(probability) in body["answer"]
    priority = "CRITICAL" if measurements is HIGH else "LOW"
    assert f"Maintenance priority: {priority}" in body["answer"]
    if kind == "mocked":
        assert probability == (0.9999 if measurements is HIGH else 0.0021)
    else:
        direct = httpx.post(containers["real_model"] + "/predict", json=measurements).json()
        assert predicted == direct
    containers["evidence"].setdefault("assessments", []).append({"kind": kind, "input": measurements, "response": body})


def test_container_health_and_discovery(containers):
    agent_url, mcp_url = containers["mocked"]
    assert httpx.get(agent_url + "/health").status_code == 200
    assert httpx.get(mcp_url + "/health").status_code == 200
    async def check():
        async with streamable_http_client(mcp_url + "/mcp") as streams:
            async with ClientSession(*streams) as session:
                await session.initialize()
                assert {t.name for t in (await session.list_tools()).tools} == {"predict_machine_failure", "calculate_maintenance_priority"}
    asyncio.run(check())


def test_container_auth(containers):
    url = containers["mocked"][0] + "/chat/query"
    for headers in ({}, {"X-Course-Password": "wrong"}):
        assert httpx.post(url, json={"question": "Explain maintenance"}, headers=headers).status_code == 401


def test_container_history(containers):
    response = query(containers["mocked"][0], "Rotational speed 1500 RPM, torque 45.5 Nm, tool wear 120 minutes",
        history=[{"role": "user", "content": "type L, air temperature 300.5 K, process temperature 310.2 K"}])
    assert response.status_code == 200 and len(response.json()["trace"]) == 2


@pytest.mark.parametrize("question,mode,expected", [
    ("torque 45.5 Nm", "estimate", "missing measurements"),
    ("Write a cat poem", "estimate", "I can help with predictive maintenance"),
    (json.dumps(dict(NORMAL, torque=-1)), "estimate", "Invalid or ambiguous"),
    (json.dumps(NORMAL), "model-alone", "cannot assess"),
])
def test_container_guardrails(containers, question, mode, expected):
    response = query(containers["mocked"][0], question, mode=mode)
    assert response.status_code == 200
    assert expected in response.json()["answer"] and response.json()["trace"] == []


def test_container_model_failure(containers):
    response = query(containers["mocked"][0], json.dumps(dict(NORMAL, torque=999)))
    assert response.status_code == 200
    body = response.json()
    assert body["trace"][0]["is_error"] and "HTTP 503" in body["trace"][0]["result"]
    assert "No completed assessment" in body["answer"]
