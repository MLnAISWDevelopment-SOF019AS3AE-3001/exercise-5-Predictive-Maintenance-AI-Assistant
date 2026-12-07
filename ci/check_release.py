"""Fail-closed production gate; only read GitHub metadata, never deploy."""

import json
import os
import re
import urllib.parse
import urllib.request

ENVIRONMENT = "rahti-production"


def verify(repository, sha, ref, enabled, confirmed, source_confirmed, get):
    if ref != "refs/heads/main":
        raise ValueError("Production deployment is restricted to main")
    if enabled != "true" or confirmed != "true" or source_confirmed != "true":
        raise ValueError("Production delivery is disabled or lacks explicit approval/source confirmation")
    if not re.fullmatch(r"[0-9a-f]{40}", sha) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("Invalid repository or exact deployment SHA")
    prefix = f"/repos/{repository}"
    if get(prefix + "/git/ref/heads/main")["object"]["sha"] != sha:
        raise ValueError("Main has advanced; dispatch and approve the current main commit")
    environment = get(prefix + "/environments/" + ENVIRONMENT)
    reviews = [r for r in environment.get("protection_rules", []) if r.get("type") == "required_reviewers"]
    if not any(r.get("reviewers") and r.get("prevent_self_review") for r in reviews):
        raise ValueError("Configure environment required reviewers with prevent-self-review")
    policy = environment.get("deployment_branch_policy") or {}
    branches = get(prefix + "/environments/" + ENVIRONMENT + "/deployment-branch-policies").get("branch_policies", [])
    if not policy.get("custom_branch_policies") or len(branches) != 1 or branches[0].get("name") != "main" or branches[0].get("type", "branch") != "branch":
        raise ValueError("Production environment must allow only the main branch")
    for workflow in ("ci.yml", "codeql.yml"):
        query = urllib.parse.urlencode({"head_sha": sha, "per_page": 100})
        runs = get(prefix + f"/actions/workflows/{workflow}/runs?{query}").get("workflow_runs", [])
        valid = [r for r in runs if r.get("head_sha") == sha and r.get("head_branch") == "main"
                 and r.get("head_repository", {}).get("full_name") == repository
                 and r.get("event") in ("push", "workflow_dispatch")
                 and r.get("status") == "completed" and r.get("conclusion") == "success"]
        if not valid:
            raise ValueError(f"No successful trusted {workflow} run for the exact main SHA")
    print("Exact main SHA, CI, CodeQL and production environment protection verified.")


def main():
    token = os.environ["GITHUB_TOKEN"]
    def get(path):
        request = urllib.request.Request("https://api.github.com" + path, headers={
            "Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        })
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    verify(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_SHA"], os.environ["GITHUB_REF"],
           os.environ.get("RAHTI_CD_ENABLED", ""), os.environ.get("CONFIRM_DEPLOYMENT", ""),
           os.environ.get("SOURCE_CONFIRMED", ""), get)


if __name__ == "__main__":
    main()
