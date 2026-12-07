# Exercise 5 requirement-to-evidence mapping

This mapping uses the assessment criteria supplied for this project (30 points).
No additional assignment/rubric file was available in the repository. Points below
are criterion weights, not awarded marks. Presentation delivery and live application
acceptance must be demonstrated separately from implementation evidence.

| Criterion | Weight | Implementation/evidence | Local verification | Production verification/status |
|---|---:|---|---|---|
| Model training experiments and deployed model | 7 | [Evaluation](model_evaluation.md), [MLflow experiments](../README.md#experiments), [training pipeline](../pipelines/pipeline_definition.py), [model API](../model_service/main.py) | Original 76 ML regression tests; actual trained-model container matches direct predictions | Model deployment and health verified in `soft-dev-proj`; earlier model-only cloud tests recorded in [deployment testing](model_deployment_testing.md). This does not verify the enhanced agent. |
| Project presentation | 3 | [Presentation/demo guide](presentation_guide.md) | Guide prepared; local fallback commands available | Presentation delivery, team speaking assignments and assessment pending |
| Trained model integrated into agent | 5 | [Agent harness](../api/routers/agent.py), [prediction client](../mcp_server/predict_machine_failure.py), [container integration tests](../tests/test_container_backend.py) | Actual trained model through the agent/MCP containers with a mocked LLM, exact results and traces | Enhanced Rahti agent/MCP and real Aitta path pending |
| Working end-to-end application | 6 | [Target architecture](architecture.md), [API contract](agent_api_integration.md), [operational handover](../openshift/OPERATIONS.md) | Backend HTTP-to-agent-to-MCP-to-model workflow verified; frontend unavailable | Full frontend + live Aitta + Rahti workflow not verified; do not claim completion |
| Customized agent logic and system prompt | 3 | [Harness and prompt](../api/routers/agent.py), [guardrails](../api/guardrails.py), [agent tests](../tests/test_agent.py) | Bounded tool loop, deterministic rendering, modes and multi-turn collection tested | Live LLM behavior pending |
| Additional functional tool | 3 | [Maintenance tool](../mcp_server/calculate_maintenance_priority.py), [MCP registration](../mcp_server/server.py) | 61 unit tests plus real HTTP discovery/invocation and container workflows | Enhanced deployed MCP verification pending |
| Guardrails | 3 | [README safeguards](../README.md#guardrails), [history tests](../tests/test_conversation_history.py), [MCP validation](../mcp_server/validation.py) | Invalid inputs/results, provenance, scope, unauthorized tools, authentication, history and failures tested | Local protection evidence does not substitute for production integration verification |
| **Total criterion weight** | **30** | **No marks claimed** | | |

## Verification baseline

The recorded Phase 6 baseline is 402 passing automated cases: 314 backend/operational
tests, 12 container tests and 76 ML tests, with zero failures/skips in the explicit
runs. See [reproducible commands](agent_api_integration.md#testing). Docker tests are
opt-in and normally skip unless enabled; do not count a skipped suite as passed.
Phase 7 reran all 402 cases successfully (zero failures/skips), using existing
images without rebuilding runtime code. See the [PR draft](pull_request_draft.md)
for the final verification and release gates.

## Release acceptance still outstanding

- Confirm the teammate cluster, namespace, MCP source labels and egress rules.
- Obtain policy-application approval after that confirmation; the policy remains unapplied.
- Execute authorized builds/rollouts and record deployed commit/digests and readiness.
- Verify model DNS, health and both predictions from the actual MCP pod.
- Run the real-Aitta verifier and retain sanitized responses, traces and latency.
- Review automatic trigger/tag reconciliation before re-enabling triggers.
- Identify the frontend deployment, verify its server-side secret/proxy and network path.
- Demonstrate the full application and deliver the presentation.

No repository document or prepared script alone proves these live acceptance items.
