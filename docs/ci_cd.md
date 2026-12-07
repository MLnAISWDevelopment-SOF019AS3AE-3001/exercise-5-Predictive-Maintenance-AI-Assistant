# GitHub Actions CI and controlled Rahti delivery

This branch includes the approved agent enhancements and current main history.
README is retained exactly from main; it is not changed by the CI/CD work.
There is no frontend source in this checkout, so no frontend tests/image or
JavaScript CodeQL language is invented. Add those checks when actual code exists.

## CI execution

[CI](../.github/workflows/ci.yml) runs on pushes to main/feature branches, PRs
targeting main and manual dispatch. Independent jobs run in parallel:

1. `Workflow syntax`: checksum-pinned actionlint validates every workflow.
2. `ML and inference API`: Python 3.12.16, original ML test requirements, `pip check`,
   and all six original test modules. Small test fixtures fit disposable test models;
   they never retrain/replace the selected production model or contact MLflow.
3. `Agent, MCP and guardrails`: a separate Python environment installs backend
   requirements, checks dependencies, runs all backend and CI/CD safety tests with
   mocked LLM/MCP services. No Aitta or Rahti credentials are assigned to CI.
4. After those jobs pass, `AMD64 images and container integration` restores the
   existing selected artifacts, builds all three images without pushing them, checks
   architecture/dependencies, and runs real container HTTP/MCP integration with a
   mocked LLM, both mock-model and actual trained-model cases, health and guardrails.
5. `CI required` runs even after failures/skips and requires every preceding job to
   succeed. Configure this as a required main-branch check when branch protection is set up.

Pip caches are keyed by each job's dependency files; BuildKit caches are separated
by image. Reports have seven-day retention. All third-party actions are pinned to
reviewed commit SHAs; actionlint and the delivery CLI archives have fixed SHA-256s.
Direct Python requirements are pinned, but existing transitive ML requirements are
not replaced with an unrelated lock. Never resolve a conflict by mixing ML and
backend dependencies into one environment.

## Existing model artifact provenance

[prepare_model](../ci/prepare_model.py) pulls this immutable existing image only:

```text
ghcr.io/samir-bk/predictive-maintenance-inference@sha256:ea3c2f6c94ce3ccb923932584addafaa1084ecfc13ad152e96ace13e5c820e0e
```

It copies `model.joblib` and `metadata.json` from an unstarted temporary container,
verifies both reviewed SHA-256 values, and restores them into the disposable CI
workspace for the unchanged inference Dockerfile. It never unpickles unverified
data, fetches credentials/MLflow artifacts, or trains the selected model. Different
existing local files are rejected instead of overwritten. Only its temporary
container is removed. Artifacts remain Git-ignored and are not uploaded as test reports.
Changing this source/digests requires an explicit model review; a mutable image tag
or arbitrary PR artifact must not replace the source.

## CodeQL

[CodeQL](../.github/workflows/codeql.yml) runs Python security-extended analysis on
the same push/PR/manual events. Python needs no compiled build. This repository is
public and CodeQL default setup was unconfigured when inspected; the workflow is
advanced setup. Do not separately enable default setup against the same code and
then assume two competing configurations are needed. CodeQL receives only contents
read and security-events write. Other workflows default to contents read.

The first actual CodeQL run reported a high-severity leading-whitespace regex
finding in the existing guardrail. An equivalent `str.lstrip()` plus fixed-word
match removes that construct without changing accepted questions or responses;
regressions cover long/Unicode whitespace and word boundaries.

CodeQL results are security analysis evidence, not proof that no vulnerabilities
exist. Review alerts separately; analysis success alone does not mean zero alerts.
Fork PR tokens may have restricted upload permissions under organization policy.

## Production is disabled until explicitly configured

[CD](../.github/workflows/cd.yml) is manual only and deploys **main only**. This branch
does not execute a deployment. Once reviewed and merged by the team (not automated
here), configure the following before authorizing a manual dispatch:

| Setting | Required configuration |
|---|---|
| Repository variable `RAHTI_CD_ENABLED` | Leave unset/false until team and permissions are confirmed; set literal `true` only to enable controlled delivery |
| Environment `rahti-production` | Must already exist; required reviewers, prevent self-review, custom branch policy allowing exactly branch `main` |
| Environment secret `RAHTI_TOKEN` | Authorized, least-privilege OpenShift identity scoped to existing teammate resources; never use the model owner's unrelated credentials |
| Existing Rahti secrets | `exercise-2-aitta` key `AITTA_API_KEY`; `exercise-5-access` key `COURSE_PASSWORD`, referenced by the existing agent deployment |
| Source/network confirmation | Niroj confirms cluster, namespace, MCP labels, namespace egress and actual model connectivity after policy approval/application |
| Exact commit checks | Successful trusted main push/manual runs of both CI and CodeQL for the exact dispatched SHA |

No Aitta key or course password is stored in GitHub CI/CD secrets. Existing pod
secret references are reused. The optional live verifier reads credentials inside
the agent pod and emits sanitized evidence, never environment dumps.

The release gate reads GitHub metadata, rejects feature refs, disabled flags, missing
approvals, unprotected environments, stale main commits and unsuccessful/fork/PR CI
runs. It repeats after environment approval to catch a changed main ref. The runner
token needs read access to actions/environment metadata; GitHub workflow permissions
are explicitly declared. No environment/settings are created by the helper.

Main can be blocked even with green CI if required reviewers or environment read
permissions are unavailable. Fix configuration with an authorized repository owner;
do not remove checks or expose a privileged token to untrusted CI.

## Authorized deployment sequence

Dispatch CD on main with `confirm_deployment` and `source_confirmed` true only after
actual team approval. `verify_live` defaults false; enabling it authorizes three
necessary real-Aitta assessments (multiple LLM rounds are possible).

After the gate and environment approval, the job installs checksum-pinned oc 4.22.22,
writes a mode-0600 temporary kubeconfig from the environment secret without a token
command-line argument, and uses normal TLS certificate validation. It never disables
TLS checks. A failed certificate check must be resolved using the correct CA, not bypassed.

The existing [deployment script](../scripts/deploy_rahti.py) accepts `--source-ref main`
and the exact `$GITHUB_SHA`. Its manual default remains `feature/agent-enhancements`
for compatibility. CD does not use a hardcoded feature commit. It reuses BuildConfigs,
services, secrets and ImageStreams, verifies permissions/quotas/source/model access,
saves rollback data, then builds/rolls out MCP before agent. It checks commit, image
digest, amd64 architecture, readiness, health and both MCP tool names.

Production concurrency never cancels an in-progress deployment. The model deployment,
model image and NetworkPolicies are never applied, rebuilt, retrained or redeployed
by CD. NetworkPolicy application remains a separate approved operation.

Rollback metadata and optional sanitized live traces are retained for 30 days. The
temporary kubeconfig is excluded from uploads and deleted in an always-run step;
hosted runners are disposable. A failed rollout stops; there is no blind automatic
rollback/retry that could change teammate resources unexpectedly.

Download the exact run's `rahti-release-*` artifact and follow the existing
[rollback and trigger reconciliation plan](../openshift/OPERATIONS.md). Triggers
remain suspended after scripted deploy/rollback until tags and trigger settings are
reviewed. Restoring ConfigChange triggers can start builds and consume quota.
No new infrastructure or public model Route is created.

## Local validation and evidence

Use the existing separate Conda environments and the
[backend/ML commands](agent_api_integration.md#testing). Additional CI/CD tests:

```sh
conda activate predictive-agent
python -m pytest -q tests/test_ci_cd.py tests/test_rahti_operations.py
```

For fresh local image validation without overwriting existing tags:

```sh
docker build --platform linux/amd64 -f api/Dockerfile -t predictive-agent:ci-validation .
docker build --platform linux/amd64 -f mcp_server/Dockerfile -t predictive-mcp:ci-validation .
docker build --platform linux/amd64 -f model_service/Dockerfile -t predictive-maintenance-inference:ci-validation .
RUN_CONTAINER_TESTS=1 PM_TEST_AGENT_IMAGE=predictive-agent:ci-validation PM_TEST_MCP_IMAGE=predictive-mcp:ci-validation PM_TEST_MODEL_IMAGE=predictive-maintenance-inference:ci-validation python -m pytest -q tests/test_container_backend.py
```

Existing model artifacts must match the pinned values before that build; the helper
can verify them without changing them. Do not overwrite or rebuild artifacts locally.
Use the official actionlint 1.7.12 binary to validate `.github/workflows/*.yml`;
the workflow records its Linux archive checksum. Local validation is separate from
actual Actions run results. Only a verified green run for the final remote SHA is
GitHub CI evidence; no local test result establishes successful production delivery.
