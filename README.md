# Predictive Maintenance AI Assistant

## Team

Team roster and presentation responsibilities are awaiting confirmation. Git history
preserves the original agent/MCP contributions and subsequent ML/backend work.

## Why this problem

Predictive maintenance connects measurable operating conditions with maintenance
review. This project demonstrates how a trained failure classifier can support a
conversational assistant while keeping predictions grounded in model results.
The synthetic dataset makes this an educational demonstration, not an industrial
safety system or a predictor of exact failure times.

## Model

The application uses a machine learning model to classify
machine operating conditions as normal or failure-related
based on six input features.

### Dataset

We use the AI4I 2020 Predictive Maintenance Dataset from
the UCI Machine Learning Repository.

- Total samples: 10,000
- Input features: 6
- Machine failure samples: 339 (3.39%)
- Training dataset: 70%
- Validation dataset: 15%
- Independent test dataset: 15%

Dataset source:
https://doi.org/10.24432/C5HS5C

### Input features

| Feature | Unit / Values |
|---|---|
| Product type | L, M, H |
| Air temperature | Kelvin |
| Process temperature | Kelvin |
| Rotational speed | RPM |
| Torque | Nm |
| Tool wear | Minutes |

The preprocessing pipeline uses one-hot encoding for
categorical features. Numerical preprocessing depends
on the selected classifier.

Identifiers and failure-specific labels are excluded
from the input features to prevent data leakage.

### Selected model

The selected model is an optimized Gradient Boosting
classifier implemented using scikit-learn.

| Parameter | Value |
|---|---|
| Algorithm | GradientBoostingClassifier |
| Number of estimators | 300 |
| Learning rate | 0.05 |
| Maximum tree depth | 3 |
| Random state | 42 |
| Classification threshold | 0.25 |

Hyperparameters were optimized using GridSearchCV with
three-fold stratified cross-validation and average
precision as the scoring metric.

The classification threshold was selected using
validation data to prioritize failure detection while
maintaining a reasonable balance with false alarms.

### Final model performance

The selected model was evaluated on an independent
holdout dataset of 1,500 samples.

| Metric | Validation | Test |
|---|---:|---:|
| Accuracy | 98.67% | 98.20% |
| Precision | 80.39% | 72.22% |
| Recall | 80.39% | 76.47% |
| F1 score | 0.8039 | 0.7429 |
| ROC-AUC | 0.9785 | 0.9745 |
| Average precision | 0.8409 | 0.7727 |

Test confusion matrix:

| Actual / Predicted | Normal | Failure |
|---|---:|---:|
| Normal | 1434 | 15 |
| Failure | 12 | 39 |

The model correctly classified 1,473 of 1,500 test
samples and detected 39 of 51 actual machine failures.

The model was not retrained or tuned using the holdout
dataset.

### Model deployment

The selected preprocessing pipeline and classifier are
serialized together and served through a FastAPI REST API.

The inference service is containerized using Docker
and deployed on CSC Rahti.

| Component | Technology |
|---|---|
| Machine learning | scikit-learn |
| Data processing | pandas, NumPy |
| Experiment tracking | MLflow |
| Training orchestration | Kubeflow Pipelines |
| Inference API | FastAPI |
| Input validation | Pydantic |
| Containerization | Docker |
| Container registry | GitHub Container Registry |
| Deployment | CSC Rahti / OpenShift |

The deployed model service exposes:

- GET /health
- POST /predict
- GET /docs
- GET /openapi.json

The inference API successfully passed:

- Normal and high-risk prediction testing.
- 13 invalid input validation tests.
- Five exact local-to-cloud prediction comparisons.
- 200 requests using four concurrent workers.
- Final deployment stability verification.
- All 76 automated regression tests passed.

All 200 requests succeeded, with zero container restarts
during the observed testing period.

Inference image:

`ghcr.io/samir-bk/predictive-maintenance-inference:v1-amd64`

The model service is operational as an internal ClusterIP
service. Cross-namespace access and end-to-end agent
integration remain pending.

### Model limitations

The dataset is synthetic and highly imbalanced.

The model predicts the dataset's machine failure label,
not the exact time of failure or remaining useful life.

The model is intended for an educational predictive
maintenance demonstration and has not been validated
for autonomous industrial safety decisions.

### Technical documentation

- [Model evaluation](docs/model_evaluation.md)
- [Deployment and production testing](docs/model_deployment_testing.md)
- [Model API integration guide](docs/model_api_integration.md)
- [Teammate deployment guide](docs/teammate_deployment_guide.md)
- [Reference HTTP client](examples/model_api_client.py)

## Application

The backend adapts the Exercise 4-style agent pattern to this predictive-maintenance
study: FastAPI chat endpoint, Aitta-compatible LLM client, bounded tool loop, MCP
server, password authentication and execution traces. It extends Niroj's existing
agent/MCP implementation rather than replacing it. The model runs as a separate
inference API; the agent image contains validation contracts, not trained artifacts.
There is no runtime dependency on the older Exercise 4 deployments.

The implemented assessment path is user measurements → strict validation → agent
→ MCP prediction tool → trained model → validated prediction → maintenance tool
→ deterministic grounded answer. General in-scope explanations use bounded
responses without unnecessary prediction calls. Optional client-supplied history
supports collecting measurements across turns; there is no server-side memory.

Verified locally: both linux/amd64 backend images, real Streamable HTTP sessions,
mocked LLM integration and actual trained-model container integration. The trained
model is deployed on Rahti and its health has been verified. Enhanced agent/MCP
Rahti rollout, cross-namespace model access, live Aitta execution and actual frontend
integration remain pending. No public application URL is claimed.

The intended frontend uses a server-side proxy to `POST /chat/query` and keeps the
course password server-side. Frontend source and its deployment were not available
in this repository. Backend readiness does not establish a working full application.

- [Agent API, local setup and test commands](docs/agent_api_integration.md)
- [Target architecture and assessment sequence](docs/architecture.md)
- [Authorized Rahti deployment and rollback](openshift/OPERATIONS.md)
- [Course requirement evidence and verification status](docs/requirements_evidence.md)
- [Presentation and demonstration guide](docs/presentation_guide.md)

## Tools

Exactly two tools are exposed by the MCP server:

| Tool | Purpose and required inputs | Returned result |
|---|---|---|
| `predict_machine_failure` | Calls the deployed trained model with flat fields: `type` (L/M/H), `air_temperature` (K), `process_temperature` (K), `rotational_speed` (RPM), `torque` (Nm), `tool_wear` (minutes). Temperatures must be positive; other numbers nonnegative and finite. | JSON text containing `prediction`, `failure_probability`, `classification_threshold`, `model_name`. The model's existing response contract is preserved. |
| `calculate_maintenance_priority` | Applies deterministic educational bands to one finite numerical `failure_probability` in [0, 1]. | Structured content and matching JSON text containing `failure_probability`, `priority`, `recommended_action`, `inspection_recommended`, `explanation`. |

| Probability band | Priority | Recommended action | Inspection recommended |
|---|---|---|---|
| 0 ≤ p < 0.10 | LOW | Continue routine monitoring. | No |
| 0.10 ≤ p < 0.25 | MODERATE | Review operating conditions and increase monitoring. | No |
| 0.25 ≤ p < 0.75 | HIGH | Arrange a maintenance inspection. | Yes |
| 0.75 ≤ p ≤ 1 | CRITICAL | Request prompt assessment by a qualified maintenance technician. | Yes |

Estimate mode requires both tools. A successful current-request prediction is
validated before maintenance can run. The maintenance arguments must contain the
exact model-returned probability, not a user assertion or an LLM estimate. If the
LLM stops after prediction, the backend completes maintenance with the trusted
stored probability. Actual calls, arguments, results and errors remain in the trace.

These maintenance bands are illustrative educational rules, not scientifically
validated industrial safety thresholds. They do not replace the model's returned
classification or its classification threshold of 0.25. Independent callers can
use the deterministic MCP tool directly; model-probability provenance for machine
assessments is enforced by the agent harness.

## Guardrails

- Scope is limited to predictive maintenance, machine measurements and this model.
  General replies follow bounded explanatory paths; unrelated requests are declined.
- Conservative parsing accepts explicit field/value text with units or model-field
  JSON. Missing values are requested, ambiguous units are clarified and measurements
  must pass the shared strict `PredictionRequest` schema. No implicit unit conversion
  or invented sensor values is permitted.
- Tool arguments must equal the user's validated measurements. MCP middleware
  validates raw arguments before SDK coercion/filtering, rejecting numerical strings,
  booleans, extra fields, invalid ranges and nonfinite numbers.
- Successful prediction results must pass `PredictionResponse` validation. Maintenance
  must follow a successful prediction in the current request and use its exact
  probability. Its structured response must match the deterministic maintenance rules.
- Tool names must be offered and authorized for the current mode. Both required
  tools must be discovered. The LLM/tool loop is bounded to four LLM rounds.
- Assessments are rendered from validated tool results, never unrestricted LLM prose.
  Failed or malformed tools produce an honest failure answer, not a replacement
  prediction. `model-alone` mode has no tools and cannot assess a machine.
- Optional history permits only user/assistant roles, at most 20 messages, 4000
  characters per message and 20000 total history characters. Only user messages
  establish measurements. Assistant history cannot establish a tool result. Conflicts
  require explicit corrections; new-machine resets discard previous measurements.
  Unclear machine identity blocks merging. Raw assistant history is not sent to the LLM.
- The synthetic dataset does not establish real-world calibrated failure risk,
  machine safety, exact failure timing or remaining useful life. Maintenance actions
  are educational suggestions for human review.

These are tested backend checks plus prompt instructions, not a claim of universal
prompt-injection protection. Conservative parsing and bounded explanations limit
conversational flexibility. Authentication is a shared course password, not a full
user/tenant authorization system. Live Aitta/frontend verification is still pending.

## Experiments

Model development was performed through multiple training
rounds, with experiment parameters and evaluation metrics
recorded in MLflow.

### MLflow experiment

Experiment name:

`exercise-5-predictive-maintenance`

### Model comparison

The following model configurations were evaluated using
validation data.

| Model | Precision | Recall | F1 score |
|---|---:|---:|---:|
| Dummy Classifier | 0.0000 | 0.0000 | 0.0000 |
| Logistic Regression | 0.6364 | 0.1373 | 0.2258 |
| Balanced Logistic Regression | 0.1365 | 0.7255 | 0.2298 |
| Random Forest | 0.7857 | 0.4314 | 0.5570 |
| Balanced Random Forest | 0.6889 | 0.6078 | 0.6458 |
| Gradient Boosting | 0.8824 | 0.5882 | 0.7059 |
| **Optimized Gradient Boosting** | **0.8039** | **0.8039** | **0.8039** |

Accuracy alone was not used for model selection because
approximately 96.6% of the dataset represents normal
machine conditions.

### Model selection

Optimized Gradient Boosting was selected because it
achieved the highest validation F1 score among the
configurations in the comparison table, with strong
recall and average precision.

Compared with the original Gradient Boosting model,
the selected configuration improved failure detection
while maintaining a reasonable precision score.

The selected model was subsequently evaluated on the
independent test dataset without additional tuning.

### Selected experiment identifiers

| Property | Value |
|---|---|
| Model name | gradient_boosting_optimized |
| MLflow run ID | a7d5378e526641f3996395757e147bbe |
| Kubeflow run ID | 5bfcc000-379b-4e7e-b531-af9696cbd66d |
| Classification threshold | 0.25 |
| Run status | FINISHED |

Training image:

`ghcr.io/samir-bk/predictive-maintenance-training:v4-amd64`

The selected MLflow run contains the model parameters,
validation metrics, holdout test metrics and serialized
model artifacts.

Model artifacts:

- model/model.joblib
- model/metadata.json

All ten recorded holdout metrics were independently
verified against the remote MLflow tracking server.

Both model artifacts were confirmed through the
MLflow user interface.

The selected model is deployed through the FastAPI
inference service on CSC Rahti.
