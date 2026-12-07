# Presentation and demonstration guide

This is a speaking/demo plan, not evidence that a presentation has been delivered.
Confirm team names, speakers, timing and the actual frontend URL before presenting.
Use the [requirement mapping](requirements_evidence.md) to tie claims to evidence.

## Suggested concise presentation

| Segment | Key message and evidence |
|---|---|
| Motivation | Show how operating measurements can support maintenance review. This is an educational decision-support example, not automated industrial safety control. |
| Dataset/problem | Synthetic AI4I 2020: 10000 rows, six inputs, 339 failures (3.39%). Predict the machine failure label, not a failure date or remaining useful life. Explain the 70/15/15 stratified split. |
| Experiments | Compare dummy, logistic regression, random forests and Gradient Boosting. Accuracy alone hides the imbalance. Show validation precision/recall/F1 from the existing [evaluation](model_evaluation.md). |
| Selection | Optimized Gradient Boosting: 300 estimators, learning rate 0.05, depth 3. GridSearchCV used average precision and three-fold stratified validation. Select using validation results, then evaluate the independent holdout without tuning against it. |
| Results | Validation F1 0.8039; test F1 0.7429, recall 0.7647, average precision 0.7727. The test confusion matrix is 1434 TN, 15 FP, 12 FN, 39 TP. Discuss the 12 missed failures rather than showing accuracy alone. |
| Tracking/deployment | MLflow experiment `exercise-5-predictive-maintenance`; Kubeflow training; serialized pipeline and metadata served through FastAPI. The trained model is deployed internally on Rahti. Show recorded artifacts/metrics from existing evidence; never reveal credentials. |
| Agent architecture | Use the [architecture diagrams](architecture.md). Explain reuse of Niroj's FastAPI/MCP harness and Exercise 4-style agent pattern, the separate trained model API, and the target frontend server proxy. |
| Tools | Prediction calls the model. Maintenance consumes its exact successful probability. Show all four priority bands and explain that they are illustrative educational rules, separate from the model's 0.25 classification threshold. |
| Guardrails/history | User-only measurement collection, missing-unit clarification, strict input/result validation, authorized tools, current-request provenance and deterministic answers. Assistant history cannot supply measurements or predictions. Demonstrate corrections and new-machine reset. |
| Limits/status | Synthetic data, uncalibrated real-world probabilities, imbalanced labels and no exact timing/RUL. State which live steps are pending; do not imply the frontend or real Aitta path was verified by mock tests. |

Do not claim marks have been awarded. The course weights total 30 points; the
guide covers evidence, while presentation delivery and full live application
acceptance are separate pending requirements.

## Demonstration scenarios

These expected probabilities were verified with the actual trained model locally
and in earlier model-only cloud testing. They are not new evidence of the enhanced
agent running on Rahti or of real Aitta integration.

| Measurement | Normal | High-risk |
|---|---:|---:|
| type | L | L |
| air_temperature (K) | 300.5 | 303.5 |
| process_temperature (K) | 310.2 | 310.0 |
| rotational_speed (RPM) | 1500 | 1300 |
| torque (Nm) | 45.5 | 65.0 |
| tool_wear (minutes) | 120 | 240 |
| Expected model class | 0 | 1 |
| Expected probability | 0.002121342094124959 | 0.9999998230512919 |
| Educational maintenance priority | LOW | CRITICAL |

For natural-language input, start each scenario with `New machine assessment:`
and the complete labelled measurements with units. Alternatively use the six-field
model JSON as the `question` string. Do not mix high-risk measurements with normal
history without a reset. Numeric strings inside model JSON are invalid.

## Live application demonstration, only when available

1. Confirm Niroj completed [deployment prerequisites](../openshift/OPERATIONS.md),
   the model policy and actual MCP-pod checks. Obtain the actual frontend URL from
   its developer; no verified public application URL is documented yet.
2. Run the authorized `python3 scripts/verify_rahti.py --execute-live` and inspect
   its exit status and sanitized evidence. It submits three assessment requests
   (each can use multiple LLM rounds), not just three LLM completion calls.
3. Use the actual frontend through its authenticated server proxy. Show the normal
   result and trace: `predict_machine_failure` then `calculate_maintenance_priority`.
4. Reset the machine, submit the high-risk measurements and show the actual model
   probability reaching maintenance unchanged. Explain why CRITICAL is an educational
   review priority, not an instruction that guarantees industrial safety.
5. Split a fresh assessment over two user turns, for example type/temperatures first,
   then speed/torque/wear. Show the missing-only clarification and final complete trace.
6. Ask an unrelated question and request an assessment in model-alone mode. Show
   refusal/no prediction instead of invented probabilities. The current model-alone
   mode uses bounded explanations, not an unrestricted raw-LLM comparison baseline.
7. End with observed limitations and actual verification status. If the live verifier
   fails, show the failure honestly and switch to the labelled fallback below.

Do not display environment dumps, passwords, API keys, secret YAML, shell history
containing credentials or browser-side credential configuration during the talk.

## Local demonstration fallback: mocked LLM, real trained model

Label this explicitly: **local backend demonstration with a mocked LLM; not live
Aitta, not Rahti, and not a verified frontend application**.

Use [setup/testing commands](agent_api_integration.md#testing). Keep the already
verified images if runtime files have not changed. With prerequisites present:

```sh
conda activate predictive-agent
RUN_CONTAINER_TESTS=1 python -m pytest -q tests/test_container_backend.py
```

The suite creates its own agent/MCP containers and a mock OpenAI-compatible service.
It checks mock-model cases separately from an actual container using the existing
inference image. It also checks authentication, tool discovery, history, clarification,
scope refusal, model failure handling and model-alone restrictions. It cleans up only
its temporary containers/network and preserves images and unrelated containers.

The evidence file `/tmp/phase5-container-evidence.json` is written by the fixture
after teardown. Inspect its `assessments` entries: `kind: trained` means the actual
trained model with a mocked LLM; `kind: mocked` means both services were mocked.
Do not label either as a real Aitta response. Show the actual recorded answer and
both trace entries, rather than a manually typed prediction. The ephemeral report
also records startup, images, UID checks, logs and resource snapshots; retain a
reviewed copy outside Git if needed for the presentation.

If Docker cannot run, use a smaller mocked-harness fallback:

```sh
python -m pytest -q tests/test_agent.py tests/test_conversation_history.py
```

Label this as automated tests rather than a running full application. An architecture
walkthrough and recorded model metrics remain useful, but are not a live demo.
