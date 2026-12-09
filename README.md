# Predictive Maintenance AI Assistant

## Team

- [Samir B K](https://github.com/Samir-BK) – ML & Backend Development
- [Niroj Gautam](https://github.com/NirojG) – Agent & MCP Development
- [Dipen Rajbanshi](https://github.com/Dipen-Rajbanshi) – Frontend Development

## Why this problem

Unexpected machine failures cause costly downtime and disrupt industrial operations. Our project combines machine learning and an AI assistant to predict machine failures, assess maintenance priorities, and support proactive maintenance decisions.

## Model

The application uses an optimized Gradient Boosting classifier to predict machine failures based on six machine operating features.

### Dataset

We use the [AI4I 2020 Predictive Maintenance Dataset](https://doi.org/10.24432/C5HS5C) from the UCI Machine Learning Repository.

- 10,000 samples with 339 machine failures (3.39%).
- Six input features: product type, air temperature, process temperature, rotational speed, torque and tool wear.
- Data split: 70% training, 15% validation and 15% testing.

### Selected model

The optimized Gradient Boosting classifier was selected after comparing multiple machine learning models tracked in MLflow.

| Parameter | Value |
|---|---|
| Algorithm | GradientBoostingClassifier |
| Number of estimators | 300 |
| Learning rate | 0.05 |
| Maximum tree depth | 3 |
| Classification threshold | 0.25 |

The model was optimized using GridSearchCV with three-fold stratified cross-validation.

### Model performance

| Metric | Validation | Test |
|---|---:|---:|
| Accuracy | 98.67% | 98.20% |
| Precision | 80.39% | 72.22% |
| Recall | 80.39% | 76.47% |
| F1 score | 0.8039 | 0.7429 |
| ROC-AUC | 0.9785 | 0.9745 |

The model correctly classified 1,473 of 1,500 independent test samples and detected 39 of 51 actual machine failures.

### Deployment

The trained model is served through a FastAPI REST API, containerized using Docker and deployed on CSC Rahti.

The deployed model passed all 76 automated regression tests and successfully handled 200 requests during concurrent testing. Live checks now confirm that our MCP service can reach the model across namespaces and return both known test predictions.

### Limitations

The model is trained on synthetic data and predicts machine failure conditions rather than the exact time of failure. It is intended for educational purposes, not autonomous industrial safety decisions.

### Documentation

- [Model evaluation](docs/model_evaluation.md)
- [Deployment and testing](docs/model_deployment_testing.md)
- [Model API integration](docs/model_api_integration.md)

## Application

The Predictive Maintenance AI Assistant extends the agent-based architecture from Exercise 4 to support machine failure prediction and maintenance recommendations.

Users provide machine operating measurements through a conversational interface. The AI agent uses MCP tools to retrieve failure predictions from the trained model and recommend appropriate maintenance actions.

### Technologies

| Component | Technology |
|---|---|
| AI agent | FastAPI |
| Frontend | Next.js and React |
| Language model | OpenRouter – `nvidia/nemotron-3.5-lightning:free` |
| Tool integration | Model Context Protocol (MCP) |
| Machine learning | scikit-learn |
| Containerization | Docker |
| Deployment | CSC Rahti / OpenShift |

### Application workflow

User input → AI Agent → MCP Tools → ML Model → Maintenance Recommendation

The backend supports input validation, multi-turn conversations and grounded responses based on actual model predictions.
Natural-language inputs can include ordinary sentences and explicit units.
`Correction:` updates supplied measurements, while `New machine assessment:`
clears measurements from the previous machine. General maintenance questions use
the configured language model without calling prediction tools in either mode.

### Running application

Open [the deployed assistant](https://exercise-5-web-ml-ai-niroj-104.2.rahtiapp.fi)
and log in with the application password. Estimate mode offers both MCP tools.
Model alone offers no tools and cannot assess a machine. The chat shows the
answer and tool trace, and sends earlier messages so missing measurements can
be supplied in a follow-up. Start a different assessment with
`New machine assessment:`.

### Quick demo prompts

In **Estimate** mode, try either complete machine assessment:

- `New machine assessment: Type L, air temperature 300.5 K, process temperature 310.2 K, rotational speed 1500 RPM, torque 45.5 Nm, and tool wear 120 minutes. Estimate failure probability and maintenance priority.`
- `New machine assessment: Type H, air temperature 305 K, process temperature 315 K, rotational speed 1350 RPM, torque 65 Nm, and tool wear 250 minutes. Estimate failure probability and maintenance priority.`

In **Model alone** mode, try:

- `In this app, what does tool wear mean, and what are the limitations of a prediction from synthetic data?`

The frontend follows the Exercise 4 login and chat structure. Its server proxy
forwards `/api/chat/query` to the agent's `/chat/query` endpoint and adds the
application password on the server. Neither provider keys nor the application
password belong in browser JavaScript or Git.

### Chat provider

CSC Aitta returned HTTP 503 because LUMI was inaccessible. We switched the
existing agent to OpenRouter's free NVIDIA model so we could complete the live
tests. This changed deployment settings only; no image rebuild was needed.
The trained Gradient Boosting model and MCP tools stayed the same.

The current settings in `openshift/deployment-agent.yaml` are:

| Setting | Value |
|---|---|
| Chat API base URL | `https://openrouter.ai/api/v1` |
| Chat model | `nvidia/nemotron-3.5-lightning:free` |
| Provider secret | `exercise-5-openrouter`, key `OPENROUTER_API_KEY` |
| Application password secret | `exercise-5-access`, key `COURSE_PASSWORD` |

The existing agent still uses the environment names `AITTA_BASE_URL` and
`AITTA_API_KEY`; they now point to OpenRouter and its separate secret. We did
not replace the shared `exercise-2-aitta` secret. Free-provider rate limits and
availability still apply. The selected model supports tool calls.

The frontend, agent and MCP run in `ml-ai-niroj-104`. The trained model runs in
`soft-dev-proj`. Model requests use the internal service URL and do not require
a public model route.

### Live verification on 7 December 2026

All eight live backend cases passed with the OpenRouter configuration:

| Check | Result |
|---|---|
| Health | Passed, HTTP 200 |
| Missing application password | Passed, HTTP 401 |
| Normal machine assessment | Passed, class 0 and LOW priority |
| High-risk machine assessment | Passed, class 1 and CRITICAL priority |
| Measurements supplied across turns | Passed |
| Missing measurements | Passed, asks for the missing values |
| Unrelated question | Passed, declines the request |
| Model-alone assessment | Passed, gives no prediction |

We then ran 35 requests from our team's wider checklist through the public
frontend. The functional checks passed for natural-language and JSON predictions,
four-turn measurement collection, corrections, new-machine resets, contextual
questions in both modes and guardrails. Prediction results matched direct model
API calls, including the corrected and replacement machine inputs.

Reviewing the generated explanations led to a small prompt correction to clarify
the model's limits and tell Model alone users to switch to Estimate for predictions.
The final prompt passed a fresh end-to-end prediction and two contextual checks,
including the instruction to switch from Model alone to Estimate. The next check
stopped when OpenRouter reported its free daily quota was exhausted (HTTP 429).
The remaining final-prompt checks need rerunning after the quota resets. The app
reports the provider problem without fabricating a prediction. Provider failures
are also simulated locally rather than deliberately interrupting the live service.

The agent logs record LLM requests and successful responses for both explanation
and assessment turns, without logging prompts or credentials. Input clarification,
scope refusals and invalid measurements are handled before LLM calls.

The successful assessment traces contain `predict_machine_failure` followed by
`calculate_maintenance_priority`, both with `is_error: false`. The maintenance
tool receives the exact probability from the model.

An additional check through the public frontend URL passed login and a full
normal assessment through the web proxy, chat provider, MCP and trained model.
This was an automated HTTP check, not a claim that every browser interaction
has been manually tested.

The deployment and verification scripts accept the Aitta and OpenRouter API URLs
and reject unexpected provider endpoints. The agent BuildConfig now uses `main`;
the deployment helper pins builds to the reviewed commit supplied by the operator.
Backend image/build triggers remain paused from the ordered deployment handover;
review the saved settings before restoring them.

## Tools

The AI agent uses two tools integrated through the Model Context Protocol (MCP).

### Machine Failure Prediction

`predict_machine_failure`

Receives six machine operating measurements and calls the deployed ML model to return the failure classification and probability.

### Maintenance Priority

`calculate_maintenance_priority`

Uses the predicted failure probability to determine maintenance priority and recommend appropriate actions.

| Failure probability | Priority |
|---|---|
| Below 10% | Low |
| 10%–below 25% | Moderate |
| 25%–below 75% | High |
| 75% and above | Critical |

Both tools work together to provide data-driven predictions and maintenance recommendations. The maintenance rules are illustrative and intended for educational purposes.

## Guardrails

The AI assistant implements the following safeguards to ensure reliable and grounded responses:

- **Scope restriction:** Declines questions unrelated to predictive maintenance and machine operating conditions.
- **Input validation:** Validates machine measurements and requests clarification when information is missing or ambiguous.
- **Grounded predictions:** Uses actual ML model results instead of generating or inventing failure probabilities.
- **Maintenance recommendations:** Calculates maintenance priority using the exact predicted failure probability.
- **Conversation history:** Uses previous user-provided measurements while preventing conflicting or invented data.
- **Error handling:** Reports tool or model failures instead of providing misleading predictions.

The assistant is intended for educational purposes and does not replace professional maintenance assessments or industrial safety decisions.

## Experiments

Multiple machine learning models were trained using Kubeflow Pipelines, with parameters and performance metrics tracked in MLflow.

**MLflow experiment:** `exercise-5-predictive-maintenance`

### Model comparison

| Model | Precision | Recall | F1 score |
|---|---:|---:|---:|
| Dummy Classifier | 0.0000 | 0.0000 | 0.0000 |
| Logistic Regression | 0.6364 | 0.1373 | 0.2258 |
| Balanced Logistic Regression | 0.1365 | 0.7255 | 0.2298 |
| Random Forest | 0.7857 | 0.4314 | 0.5570 |
| Balanced Random Forest | 0.6889 | 0.6078 | 0.6458 |
| Gradient Boosting | 0.8824 | 0.5882 | 0.7059 |
| **Optimized Gradient Boosting** | **0.8039** | **0.8039** | **0.8039** |

### Model selection

Optimized Gradient Boosting was selected because it achieved the highest validation F1 score while maintaining a strong balance between precision and recall. Accuracy alone was not sufficient due to the highly imbalanced dataset.

The selected model was evaluated on an independent test dataset and deployed on CSC Rahti.

### Selected experiment

| Property | Value |
|---|---|
| Model | `gradient_boosting_optimized` |
| MLflow run ID | `a7d5378e526641f3996395757e147bbe` |
| Kubeflow run ID | `5bfcc000-379b-4e7e-b531-af9696cbd66d` |
| Classification threshold | 0.25 |
| Status | FINISHED |
