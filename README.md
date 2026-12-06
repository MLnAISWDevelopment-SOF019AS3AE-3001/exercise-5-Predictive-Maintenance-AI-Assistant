# Predictive Maintenance AI Assistant

## Team

## Why this problem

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

## Tools

## Guardrails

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
