"""Workflow and release-gate checks; never call GitHub or Rahti."""

import copy
import hashlib
import json
from pathlib import Path
import re

import pytest
import yaml

from ci import check_release, prepare_model

ROOT = Path(__file__).resolve().parents[1]
REPO = "team/project"
SHA = "a" * 40


def api_fixture():
    environment = {
        "protection_rules": [{"type": "required_reviewers", "reviewers": [{"id": 1}], "prevent_self_review": True}],
        "deployment_branch_policy": {"custom_branch_policies": True},
    }
    run = {"head_sha": SHA, "head_branch": "main", "head_repository": {"full_name": REPO},
           "event": "push", "status": "completed", "conclusion": "success"}
    data = {"environment": environment, "branches": {"branch_policies": [{"name": "main", "type": "branch"}]},
            "ci.yml": {"workflow_runs": [copy.deepcopy(run)]}, "codeql.yml": {"workflow_runs": [copy.deepcopy(run)]}}
    def get(path):
        if path.endswith("/git/ref/heads/main"):
            return {"object": {"sha": SHA}}
        if path.endswith("/deployment-branch-policies"):
            return data["branches"]
        if "/actions/workflows/" in path:
            assert "head_sha=" + SHA in path
            return data[path.split("/workflows/")[1].split("/")[0]]
        return data["environment"]
    return data, get


def test_release_requires_exact_successful_main_and_protected_environment():
    _, get = api_fixture()
    check_release.verify(REPO, SHA, "refs/heads/main", "true", "true", "true", get)


@pytest.mark.parametrize("field,value", [("ref", "refs/heads/feature/ci-cd"), ("enabled", ""),
    ("confirmed", "false"), ("source_confirmed", "false"), ("sha", "not-a-sha")])
def test_release_disabled_paths_make_no_api_calls(field, value):
    values = dict(repository=REPO, sha=SHA, ref="refs/heads/main", enabled="true", confirmed="true", source_confirmed="true")
    values[field] = value
    with pytest.raises(ValueError):
        check_release.verify(**values, get=lambda path: pytest.fail("No network access should occur"))


@pytest.mark.parametrize("failure", ["reviewers", "self-review", "branch", "wildcard", "tag", "ci-failed", "codeql-failed", "pr", "fork", "sha", "running", "old-main"])
def test_release_rejects_untrusted_or_unverified_runs(failure):
    data, get = api_fixture()
    if failure == "reviewers":
        data["environment"]["protection_rules"] = []
    elif failure == "self-review":
        data["environment"]["protection_rules"][0]["prevent_self_review"] = False
    elif failure in ("branch", "wildcard", "tag"):
        data["branches"]["branch_policies"][0].update(
            name="*" if failure == "wildcard" else "main",
            type="tag" if failure == "tag" else "branch")
        if failure == "branch":
            data["environment"]["deployment_branch_policy"] = {}
    elif failure == "codeql-failed":
        data["codeql.yml"]["workflow_runs"][0]["conclusion"] = "failure"
    elif failure == "old-main":
        original = get
        def get(path):
            return {"object": {"sha": "b"*40}} if path.endswith("/git/ref/heads/main") else original(path)
    else:
        run = data["ci.yml"]["workflow_runs"][0]
        if failure == "ci-failed": run["conclusion"] = "failure"
        if failure == "pr": run["event"] = "pull_request"
        if failure == "fork": run["head_repository"]["full_name"] = "fork/project"
        if failure == "sha": run["head_sha"] = "b"*40
        if failure == "running": run["status"] = "in_progress"
    with pytest.raises(ValueError):
        check_release.verify(REPO, SHA, "refs/heads/main", "true", "true", "true", get)


def test_artifact_loader_refuses_changed_local_artifacts(monkeypatch, tmp_path):
    monkeypatch.setattr(prepare_model, "HASHES", {"model.joblib": hashlib.sha256(b"trusted").hexdigest()})
    (tmp_path / "model.joblib").write_bytes(b"changed")
    monkeypatch.setattr(prepare_model.subprocess, "run", lambda *a, **k: pytest.fail("No Docker access for mismatched local data"))
    with pytest.raises(ValueError, match="checksum mismatch"):
        prepare_model.restore(tmp_path)
    assert (tmp_path / "model.joblib").read_bytes() == b"changed"


def test_verified_existing_artifacts_are_not_modified(monkeypatch, tmp_path):
    expected = b"trusted"
    monkeypatch.setattr(prepare_model, "HASHES", {"model.joblib": hashlib.sha256(expected).hexdigest()})
    p = tmp_path / "model.joblib"
    p.write_bytes(expected)
    before = p.stat().st_mtime_ns
    monkeypatch.setattr(prepare_model.subprocess, "run", lambda *a, **k: pytest.fail("No pull needed"))
    prepare_model.restore(tmp_path)
    assert p.stat().st_mtime_ns == before


def test_workflow_structure_permissions_and_delivery_gates():
    workflows = {p.stem: yaml.safe_load(p.read_text()) for p in (ROOT / ".github/workflows").glob("*.yml")}
    assert set(workflows) == {"ci", "codeql", "cd"}
    for workflow in workflows.values():
        assert workflow["permissions"] == {"contents": "read"}
        assert "pull_request_target" not in workflow["on"]
        for job in workflow["jobs"].values():
            for step in job.get("steps", []):
                if "uses" in step:
                    assert re.fullmatch(r"[^@]+@[0-9a-f]{40}", step["uses"])
    ci = workflows["ci"]
    assert set(ci["on"]) == {"push", "pull_request", "workflow_dispatch"}
    assert set(ci["jobs"]["required"]["needs"]) == {"ml", "backend", "workflows", "docker"}
    assert set(ci["jobs"]["docker"]["needs"]) == {"ml", "backend", "workflows"}
    assert "secrets." not in (ROOT / ".github/workflows/ci.yml").read_text()
    cd = workflows["cd"]
    assert set(cd["on"]) == {"workflow_dispatch"}
    assert cd["concurrency"]["cancel-in-progress"] is False
    assert cd["jobs"]["deploy"]["environment"]["name"] == check_release.ENVIRONMENT
    assert "refs/heads/main" in cd["jobs"]["deploy"]["if"]
    assert "RAHTI_CD_ENABLED" in cd["jobs"]["deploy"]["if"]
    for item in cd["on"]["workflow_dispatch"]["inputs"].values():
        assert item["default"] is False
    text = (ROOT / ".github/workflows/cd.yml").read_text()
    assert '--source-ref main --commit "$GITHUB_SHA"' in text
    assert "model_service/k8s/networkpolicy.yaml" not in text
    assert "--insecure-skip-tls-verify" not in text


def test_temporary_cd_credentials_are_private_and_not_uploaded(monkeypatch, tmp_path):
    cd = yaml.safe_load((ROOT / ".github/workflows/cd.yml").read_text())
    steps = cd["jobs"]["deploy"]["steps"]
    auth = next(s for s in steps if s.get("name", "").startswith("Create temporary"))
    code = auth["run"].split("<<'PY'\n", 1)[1].rsplit("\nPY", 1)[0]
    path = tmp_path / "kubeconfig"
    monkeypatch.setenv("RAHTI_TOKEN", "fixture-only-value")
    monkeypatch.setenv("KUBECONFIG", str(path))
    exec(compile(code, "workflow-auth", "exec"), {})
    config = json.loads(path.read_text())
    assert config["users"][0]["user"]["token"] == "fixture-only-value"
    assert path.stat().st_mode & 0o777 == 0o600
    assert "insecure-skip-tls-verify" not in config["clusters"][0]["cluster"]
    upload = next(s for s in steps if s.get("uses", "").startswith("actions/upload-artifact"))
    assert "KUBECONFIG" not in upload["with"]["path"] and "kubeconfig" not in upload["with"]["path"]
    cleanup = steps[-1]
    assert cleanup["if"] == "always()"
    cleanup_code = cleanup["run"].split("<<'PY'\n", 1)[1].rsplit("\nPY", 1)[0]
    exec(compile(cleanup_code, "workflow-cleanup", "exec"), {})
    assert not path.exists()
