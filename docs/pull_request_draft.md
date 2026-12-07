# Prepared pull request — not created

Title: **Complete grounded maintenance agent, MCP tools and conversation history**

## Description

The predictive-maintenance agent previously exposed one prediction tool and could
return an unrestricted LLM answer without a successful model call. This branch
adds an educational maintenance-priority tool, enforces user-measurement and
model-result provenance, and supports bounded client conversation history while
preserving `/chat/query`, password authentication, modes and execution traces.

The work extends the existing Niroj agent/MCP architecture. All original commits
and contributions are preserved; no enhancement commits were squashed. Training,
preprocessing, model artifacts, model API schemas and frontend implementation are
unchanged. The existing model deployment/service manifests are preserved; the new
selective ingress policy is a separate, unapplied manifest.

## Implementation

- Register exactly prediction and maintenance tools; preserve six flat prediction
  arguments and JSON-text response. Remove the validator monkey patch and validate
  raw arguments through the public pinned MCP 2.3.0 middleware interface.
- Calculate LOW/MODERATE/HIGH/CRITICAL priorities with strict finite probability
  validation and typed structured results. Bands are educational, not safety thresholds.
- Validate current-request prediction results and exact probability propagation;
  reject unavailable tools, altered arguments and fabricated maintenance results.
  Deterministic rendering prevents unrestricted LLM prediction prose reaching users.
- Collect explicit measurements across user history only, with strict role/size limits,
  corrections, conflict clarification and new-machine resets. No storage/session database.
- Pin verified direct backend dependencies and Python image version; exclude unrelated
  files from Docker contexts; preserve arbitrary non-root UID compatibility.
- Prepare branch-correct BuildConfigs, selective cross-namespace policy, gated deployment,
  rollback and credential-safe live verification scripts. No pending policy was applied.
- Document tools, safeguards, API/frontend contract, target architecture, rubric evidence
  and presentation/demo options, keeping verified and pending work distinct.

## Testing evidence

Recorded Phase 6 baseline: **402 passed, 0 failed, 0 skipped** in explicit runs:
314 backend/operational, 12 opt-in Docker integration and 76 original ML tests.
Phase 7 documentation-only verification reran the same suites: **402 passed,
0 failed, 0 skipped** (326 backend/container and 76 ML). No Docker rebuild was
needed because runtime files did not change. README headings/section preservation,
65 internal links/anchors, API JSON examples, metrics, thresholds, whitespace and
secret-pattern checks also passed.

Both backend images built for linux/amd64 and ran under an arbitrary UID with
dropped capabilities. Agent/MCP imports also passed read-only filesystem checks.
Container tests covered the complete backend path with a mocked LLM, both mock-model
and actual trained-model cases, exact direct-model matches, traces, history and failures.
These tests do not establish live Aitta or complete frontend integration.

Dependency, whitespace and secret-pattern checks passed in implementation phases.
Operational scripts have mocked regression coverage, not live deployment proof.
See [reproducible test commands](agent_api_integration.md#testing).

## Deployment status and remaining acceptance

- Existing trained model deployed and healthy on Rahti; latest Phase 6 health check
  returned HTTP 200, `healthy`, `model_loaded: true`.
- Enhanced agent/MCP rollout is pending authorized teammate execution. Repository
  manifests target `ml-ai-niroj-104`, whose live workloads are inaccessible to the
  model namespace operator. Actual cluster/namespace/source labels need confirmation.
- Selective `allow-team-model-access` policy is server-dry-run validated but **unapplied**.
- Actual cross-namespace model access, real Aitta traces and frontend server path
  remain unverified. Frontend source/deployment was unavailable in this checkout.
- Automatic triggers must be reviewed/reconciled after the scripted rollout or rollback.

## Known limitations

Natural-language collection is deliberately conservative; ambiguity can require
resetting an assessment. General explanations are bounded, not unrestricted chat.
An unstated switch between machines cannot be inferred. The shared course password
does not provide full per-user authorization. SDK middleware is provisional and
transitive dependencies/base image tags are not fully content-locked. Local resource
snapshots do not establish production capacity. Synthetic dataset probabilities are
not calibrated real-world risks, exact failure timing or remaining useful life.

## Review/release gates

- Review backend validation, API compatibility and documentation against the code.
- Confirm teammate source identity/egress; approve and verify the selective policy.
- Execute authorized MCP-first deployment with recorded rollback images and commit/digests.
- Run real-Aitta normal/high-risk/history checks and retain sanitized actual traces.
- Verify frontend server proxy, secret handling and connectivity; deliver the presentation.
- Obtain approval before pushing the new documentation commits, creating a PR or merging.

This document is a draft PR body, not a request already published on GitHub and
not a claim that the project is fully production-ready.
