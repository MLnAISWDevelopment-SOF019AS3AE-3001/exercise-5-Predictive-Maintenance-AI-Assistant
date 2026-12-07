"""Preflight or deploy the EXISTING teammate backend; never applies model policies.

Run preflight first. --execute --source-confirmed authorizes ordered mutations.
Rollback restores recorded images and build sources but intentionally leaves automatic
triggers suspended, preventing a new :latest image from undoing the rollback.
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess

SERVER = "https://api.2.rahti.csc.fi:6443"
NAMESPACE = "ml-ai-niroj-104"
REPO = "https://github.com/MLnAISWDevelopment-SOF019AS3AE-3001/exercise-5-Predictive-Maintenance-AI-Assistant.git"
SERVICES = ("exercise-5-mcp", "exercise-5-agent")
TRIGGER = "image.openshift.io/triggers"
MCP_DISCOVERY_CODE = """import asyncio
from mcp.client.streamable_http import streamable_http_client
from mcp.client.session import ClientSession
async def check():
    async with streamable_http_client('http://127.0.0.1:8000/mcp') as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()
            assert {t.name for t in (await session.list_tools()).tools} == {'predict_machine_failure', 'calculate_maintenance_priority'}
asyncio.run(check())
"""


def image_reference(reference, digest):
    base = reference.split("@")[0]
    parent, leaf = base.rsplit("/", 1)
    return parent + "/" + leaf.split(":")[0] + "@" + digest


def oc(*args, obj=False):
    result = subprocess.run(["oc", "--server=" + SERVER, "-n", NAMESPACE, *args],
                            text=True, capture_output=True, check=True)
    return json.loads(result.stdout) if obj else result.stdout.strip()


def get(kind, name):
    return oc("get", kind, name, "-o", "json", obj=True)


def patch(kind, name, spec):
    oc("patch", kind, name, "--type=merge", "-p", json.dumps(spec))


def quantity(value):
    """Normalize CPU and byte quantities used by ResourceQuota status."""
    text = str(value)
    factors = {"m": 0.001, "Ki": 1024, "Mi": 1024**2, "Gi": 1024**3,
               "Ti": 1024**4, "k": 1000, "M": 1000**2, "G": 1000**3}
    for suffix in sorted(factors, key=len, reverse=True):
        if text.endswith(suffix):
            return float(text[:-len(suffix)]) * factors[suffix]
    return float(text)


def check_quota(status, required):
    for key, amount in required.items():
        hard = status.get("hard", {})
        if key in hard:
            used = quantity(status.get("used", {}).get(key, "0"))
            available = quantity(hard[key]) - used
            if available < amount:
                raise RuntimeError(f"Insufficient quota {key}: available={available}, required={amount}")


def paused_triggers(deployment):
    triggers = json.loads(deployment["metadata"].get("annotations", {}).get(TRIGGER, "[]"))
    for trigger in triggers:
        trigger["paused"] = True
    return json.dumps(triggers)


def preflight():
    if oc("whoami", "--show-server").rstrip("/") != SERVER:
        raise RuntimeError("Wrong cluster")
    # Explicit namespaces on every command avoid changing the operator's current project.
    for verb, resource in [
        ("get", "deployments.apps"), ("patch", "deployments.apps"),
        ("list", "pods"),
        ("get", "buildconfigs.build.openshift.io"), ("patch", "buildconfigs.build.openshift.io"),
        ("create", "buildconfigs.build.openshift.io/instantiate"),
        ("list", "builds.build.openshift.io"), ("watch", "builds.build.openshift.io"),
        ("get", "imagestreamtags.image.openshift.io"), ("get", "secrets"),
        ("list", "resourcequotas"), ("list", "appliedclusterresourcequotas.quota.openshift.io"),
        ("create", "pods/exec"),
    ]:
        if oc("auth", "can-i", verb, resource) != "yes":
            raise RuntimeError(f"Missing permission: {verb} {resource}")
    snapshot = {"namespace": NAMESPACE, "server": SERVER, "services": {}}
    reserve = {"limits.cpu": 0.5, "limits.memory": 1024**3,
               "requests.cpu": 0.2, "requests.memory": 512 * 1024**2, "pods": 1}
    for name in SERVICES:
        deployment, bc = get("deployment", name), get("bc", name)
        if bc["spec"]["source"].get("git", {}).get("uri") != REPO:
            raise RuntimeError(f"Unexpected Git repository: {name}")
        if bc["spec"]["strategy"].get("type") != "Docker":
            raise RuntimeError(f"Unexpected build strategy: {name}")
        role = "mcp" if name.endswith("mcp") else "agent"
        if bc["spec"]["strategy"]["dockerStrategy"].get("dockerfilePath") != f"{'mcp_server' if role == 'mcp' else 'api'}/Dockerfile":
            raise RuntimeError(f"Unexpected Dockerfile: {name}")
        if bc["spec"]["source"].get("contextDir", "") not in ("", "."):
            raise RuntimeError(f"Repository-root build context required: {name}")
        if bc["spec"]["output"].get("to") != {"kind": "ImageStreamTag", "name": name + ":latest"}:
            raise RuntimeError(f"Unexpected image output: {name}")
        if deployment["spec"].get("replicas") != 1:
            raise RuntimeError(f"Review rollout/quota plan for replica count: {name}")
        if deployment["spec"]["template"]["metadata"].get("labels", {}).get("app") != name:
            raise RuntimeError(f"Unexpected source pod labels: {name}")
        if deployment.get("status", {}).get("readyReplicas", 0) != 1:
            raise RuntimeError(f"Existing deployment is not ready; inspect before mutation: {name}")
        containers = deployment["spec"]["template"]["spec"]["containers"]
        if len(containers) != 1 or containers[0]["name"] != role:
            raise RuntimeError(f"Unexpected container layout: {name}")
        c = containers[0]
        envs = {e["name"]: e for e in c.get("env", [])}
        expected_urls = ({"MODEL_API_URL": "http://predictive-maintenance-model.soft-dev-proj.svc.cluster.local:8000"}
                         if role == "mcp" else {"MCP_URL": "http://exercise-5-mcp:8000", "AITTA_BASE_URL": "https://aitta-api.csc.fi/openai/v1"})
        if any(envs.get(key, {}).get("value", "").rstrip("/") != value for key, value in expected_urls.items()):
            raise RuntimeError(f"Review service URL configuration for {name}; no changes made")
        if role == "agent" and any("secretKeyRef" not in envs.get(key, {}).get("valueFrom", {}) for key in ("AITTA_API_KEY", "COURSE_PASSWORD")):
            raise RuntimeError("Agent credentials must use existing secretKeyRef entries")
        for tier in ("limits", "requests"):
            for field in ("cpu", "memory", "ephemeral-storage"):
                key = tier + "." + field
                reserve[key] = max(reserve.get(key, 0), quantity(c.get("resources", {}).get(tier, {}).get(field, "0")),
                                   quantity(bc["spec"].get("resources", {}).get(tier, {}).get(field, "0")))
        for env in c.get("env", []):
            ref = env.get("valueFrom", {}).get("secretKeyRef")
            if ref:
                oc("get", "secret", ref["name"], "-o", "name")  # names only, never .data
        get("service", name)
        get("istag", name + ":latest")
        pods = oc("get", "pods", "-l", "app=" + name, "-o", "json", obj=True)["items"]
        image_ids = {
            state.get("imageID", "").split("://")[-1]
            for pod in pods for state in pod.get("status", {}).get("containerStatuses", [])
            if state.get("name") == role and state.get("ready")
        }
        if len(image_ids) != 1:
            raise RuntimeError(f"Cannot identify one ready running image for rollback: {name}")
        running_image = image_ids.pop()
        if "@sha256:" not in running_image:
            raise RuntimeError(f"Running image reference is not rollback-safe: {name}")
        snapshot["services"][name] = {
            "image": running_image, "original_spec_image": c["image"], "container": role,
            "deployment_trigger": deployment["metadata"].get("annotations", {}).get(TRIGGER),
            "build_source": bc["spec"]["source"], "build_triggers": bc["spec"].get("triggers", []),
        }
    builds = oc("get", "builds", "-o", "json", obj=True)["items"]
    if any(b.get("status", {}).get("phase") in ("New", "Pending", "Running") for b in builds):
        raise RuntimeError("Active builds exist; wait before reserving build/surge capacity")
    quotas = oc("get", "resourcequota", "-o", "json", obj=True)["items"]
    applied = oc("get", "appliedclusterresourcequota", "-o", "json", obj=True)["items"]
    for quota in quotas:
        check_quota(quota.get("status", {}), reserve)
    for quota in applied:
        check_quota(quota.get("status", {}).get("total", {}), reserve)
    print("Permissions, existing infrastructure and build/one-pod surge quota checks passed.")
    return snapshot


def suspend(name):
    patch("deployment", name, {"metadata": {"annotations": {TRIGGER: paused_triggers(get("deployment", name))}}})
    patch("bc", name, {"spec": {"triggers": []}})


def rollback(snapshot):
    if snapshot["namespace"] != NAMESPACE or snapshot["server"] != SERVER:
        raise RuntimeError("Rollback target mismatch")
    for name in reversed(SERVICES):
        saved = snapshot["services"][name]
        suspend(name)
        patch("bc", name, {"spec": {"source": saved["build_source"]}})
        oc("set", "image", "deployment/" + name, saved["container"] + "=" + saved["image"])
        oc("rollout", "status", "deployment/" + name, "--timeout=180s")
    print("Recorded images restored. Triggers remain suspended; reconcile tags before re-enabling them.")


def deploy(commit, snapshot, directory, source_ref="feature/agent-enhancements"):
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Supply the full reviewed Git commit SHA")
    if source_ref not in ("main", "feature/agent-enhancements"):
        raise ValueError("Only reviewed main/enhancement sources are supported")
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    (directory / "rollback.json").write_text(json.dumps(snapshot, indent=2))
    print("Rollback snapshot saved before mutation:", directory / "rollback.json")
    for name in SERVICES:
        suspend(name)  # Prevent ConfigChange/ImageChange races while updating sources.
    for name in SERVICES:  # MCP first, then agent; never touch the model deployment.
        patch("bc", name, {"spec": {"source": {"git": {"ref": source_ref}}}})
        build_name = oc("start-build", name, "--commit=" + commit, "-o", "name")
        oc("wait", "--for=jsonpath={.status.phase}=Complete", build_name, "--timeout=600s")
        build = get("build", build_name.split("/")[-1])
        actual = build["metadata"].get("annotations", {}).get("openshift.io/build.commit.id")
        recorded_revision = build.get("spec", {}).get("revision", {}).get("git", {}).get("commit")
        if actual and recorded_revision and actual != recorded_revision:
            raise RuntimeError("Build annotation and recorded Git revision disagree")
        actual = actual or recorded_revision
        if actual != commit:
            raise RuntimeError(f"Build commit not independently confirmed for {name}: {actual}")
        image = get("istag", name + ":latest")["image"]
        digest = build.get("status", {}).get("output", {}).get("to", {}).get("imageDigest")
        if not digest or image["metadata"]["name"] != digest:
            raise RuntimeError("Built digest does not match ImageStreamTag; do not deploy")
        metadata = image.get("dockerImageMetadata", {})
        if metadata.get("Architecture", metadata.get("architecture")) != "amd64":
            raise RuntimeError("Image architecture was not verified as amd64")
        reference = image_reference(image["dockerImageReference"], digest)
        oc("set", "image", "deployment/" + name, snapshot["services"][name]["container"] + "=" + reference)
        oc("rollout", "status", "deployment/" + name, "--timeout=180s")
        role = snapshot["services"][name]["container"]
        oc("exec", "deployment/" + name, "-c", role, "--", "python", "-c",
           "import urllib.request; r=urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=10); assert r.status==200")
        if name.endswith("mcp"):
            oc("exec", "deployment/" + name, "-c", role, "--", "python", "-c",
               MCP_DISCOVERY_CODE)
        print("Verified rollout:", name, commit, digest)
    print("Both deployments ready. Automatic build/image triggers remain suspended pending live verification.")
    print("Do not restore triggers before reconciling :latest tags and reviewing automatic-build quota.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--source-confirmed", action="store_true")
    parser.add_argument("--commit")
    parser.add_argument("--source-ref", choices=("main", "feature/agent-enhancements"), default="feature/agent-enhancements")
    parser.add_argument("--rollback", type=Path)
    parser.add_argument("--snapshot-dir", type=Path, default=Path.home() / ("rahti-rollback-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")))
    args = parser.parse_args()
    if args.execute and not args.source_confirmed:
        parser.error("Require confirmation of cluster, namespace, labels and model connectivity with --source-confirmed")
    if args.rollback:
        if not args.execute:
            parser.error("Rollback requires --execute and --source-confirmed")
        # Recheck permissions before any rollback mutation, without requiring new build headroom.
        for verb, resource in [("patch", "deployments.apps"), ("patch", "buildconfigs.build.openshift.io")]:
            if oc("auth", "can-i", verb, resource) != "yes":
                raise RuntimeError("Rollback permission denied")
        rollback(json.loads(args.rollback.read_text()))
    else:
        snapshot = preflight()
        if args.execute:
            subprocess.run(["sh", str(Path(__file__).with_name("check_model_connectivity.sh"))], check=True)
            deploy(args.commit or "", snapshot, args.snapshot_dir, args.source_ref)
        else:
            print("Read-only preflight complete; no resources changed.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Stopped: {exc}. Inspect the failure and propose rollback before further changes.")
