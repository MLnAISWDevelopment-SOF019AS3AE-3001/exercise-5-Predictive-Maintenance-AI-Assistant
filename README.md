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

The deployed model passed all 76 automated regression tests and successfully handled 200 requests during concurrent testing. Cross-namespace agent integration remains pending.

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
| Language model | CSC Aitta – Gemma 4 |
| Tool integration | Model Context Protocol (MCP) |
| Machine learning | scikit-learn |
| Containerization | Docker |
| Deployment | CSC Rahti / OpenShift |

### Application workflow

User input → AI Agent → MCP Tools → ML Model → Maintenance Recommendation

The backend supports input validation, multi-turn conversations and grounded responses based on actual model predictions.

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
