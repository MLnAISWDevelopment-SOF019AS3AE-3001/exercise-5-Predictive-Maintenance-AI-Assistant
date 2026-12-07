# Predictive Maintenance Model API — Integration Guide

## 1. Overview

The model service provides machine failure classification through
a FastAPI REST API backed by an optimized Gradient Boosting model.

The trained preprocessing pipeline and classifier are loaded
once during application startup.

API version: 1.0.0

## 2. Service Addresses

### CSC Rahti

Internal service URL:

http://predictive-maintenance-model.soft-dev-proj.svc.cluster.local:8000

The service is deployed as an internal ClusterIP service.

Same-namespace connectivity has been verified.

Cross-namespace connectivity requires an appropriate network
policy and must be verified from the consuming application pod.

### Local Development

The inference image is publicly available:

ghcr.io/samir-bk/predictive-maintenance-inference:v1-amd64

Run the model locally:

```bash
docker run -d \
  --name predictive-maintenance-model-dev \
  --platform linux/amd64 \
  --memory=512m \
  --cpus=0.5 \
  -p 127.0.0.1:8005:8000 \
  ghcr.io/samir-bk/predictive-maintenance-inference:v1-amd64
```

Local API address:

http://127.0.0.1:8005

The Docker image contains the trained model and its metadata.
No MLflow credentials or model downloads are required.

### Environment Configuration

The consuming application should configure the model address
through an environment variable rather than hardcoding it.

Suggested variable:

MODEL_API_URL

Example for a locally running MCP process:

MODEL_API_URL=http://127.0.0.1:8005

Example for an authorized Rahti application:

MODEL_API_URL=http://predictive-maintenance-model.soft-dev-proj.svc.cluster.local:8000

If the MCP application runs in a separate Docker container,
use an appropriate shared Docker network and container hostname
instead of localhost.

## 3. Available Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /health | Check model availability |
| POST | /predict | Predict machine failure |
| GET | /docs | Swagger UI |
| GET | /openapi.json | OpenAPI specification |

## 4. Health Endpoint

Request:

GET /health

Successful response: HTTP 200

```json
{
  "status": "healthy",
  "model_loaded": true,
  "model_name": "gradient_boosting_optimized"
}
```

The health endpoint confirms that the model has been initialized.
It does not perform an actual prediction.

## 5. Prediction Request

Endpoint:

POST /predict

Content-Type: application/json

All six fields are required.

| Field | Data type | Unit | Validation |
|---|---|---|---|
| type | String | Product variant | L, M or H |
| air_temperature | Number | Kelvin | Greater than 0 |
| process_temperature | Number | Kelvin | Greater than 0 |
| rotational_speed | Number | RPM | Non-negative |
| torque | Number | Nm | Non-negative |
| tool_wear | Number | Minutes | Non-negative |

Product type represents the product quality variant:

- L: Low
- M: Medium
- H: High

The API uses strict input validation.

Additional fields, missing fields, invalid product types,
invalid numerical values and non-finite numbers are rejected.

Numerical values must not be supplied as strings.

The API does not enforce the complete operating ranges of the
training dataset. Valid JSON input does not necessarily mean
the operating conditions are realistic.

## 6. Normal Machine Example

Request:

```json
{
  "type": "L",
  "air_temperature": 300.5,
  "process_temperature": 310.2,
  "rotational_speed": 1500,
  "torque": 45.5,
  "tool_wear": 120
}
```

Verified response:

```json
{
  "prediction": 0,
  "failure_probability": 0.002121342094124959,
  "classification_threshold": 0.25,
  "model_name": "gradient_boosting_optimized"
}
```

## 7. High-Risk Machine Example

Request:

```json
{
  "type": "L",
  "air_temperature": 303.5,
  "process_temperature": 310.0,
  "rotational_speed": 1300,
  "torque": 65.0,
  "tool_wear": 240
}
```

Verified response:

```json
{
  "prediction": 1,
  "failure_probability": 0.9999998230512919,
  "classification_threshold": 0.25,
  "model_name": "gradient_boosting_optimized"
}
```

Both examples were verified locally and on CSC Rahti.

## 8. Prediction Response Contract

| Field | Data type | Meaning |
|---|---|---|
| prediction | Integer | 0 = normal, 1 = failure |
| failure_probability | Number | Model-estimated probability between 0 and 1 |
| classification_threshold | Number or null | Decision threshold |
| model_name | String | Identifier of the loaded model |

The currently deployed model uses a threshold of 0.25.

A probability greater than or equal to 0.25 produces class 1.
A probability below 0.25 produces class 0.

The consuming application should use the returned prediction
rather than independently applying a different threshold.

## 9. Error Handling

Invalid requests return HTTP 422.

Example response for a negative torque value:

```json
{
  "detail": [
    {
      "type": "greater_than_equal",
      "loc": ["body", "torque"],
      "msg": "Input should be greater than or equal to 0"
    }
  ]
}
```

The exact validation message may depend on the invalid input.

The consuming application should handle:

- HTTP 422: Invalid or incomplete input.
- HTTP 5xx: Server-side failure.
- Connection errors: Model service unavailable.
- Request timeouts: Model service did not respond in time.

A failed request must not be interpreted as a normal machine
prediction.

## 10. AI Agent Integration Requirements

The AI agent should:

- Collect all six required input features.
- Request clarification when required values are missing.
- Preserve the expected measurement units.
- Call the deployed prediction tool for machine predictions.
- Use the actual returned classification and probability.
- Explain the prediction in understandable language.
- Avoid inventing sensor values or model results.
- Report model service failures honestly.
- Decline questions outside the application's defined scope.
- Avoid presenting model predictions as guaranteed outcomes.

The model service does not provide an LLM, MCP server,
conversational memory or natural-language explanations.

These responsibilities belong to the consuming AI application.

## 11. Model Limitations

The model was trained using the synthetic AI4I 2020 Predictive
Maintenance Dataset.

It predicts the dataset's machine failure label and does not
predict an exact failure date or remaining useful life.

The classification threshold was selected using validation data.

Model probabilities should not be treated as calibrated
real-world failure probabilities.

The service is intended for an educational predictive
maintenance demonstration, not autonomous industrial
safety decisions.

## 12. Related Documentation

- [Agent API and conversation history](agent_api_integration.md)
- [Authorized cross-namespace deployment operations](../openshift/OPERATIONS.md)

- [Model evaluation](model_evaluation.md)
- [Deployment and production testing](model_deployment_testing.md)
- [API implementation](../model_service/main.py)
- [Request and response schemas](../model_service/schemas.py)
- [Inference implementation](../ml/inference.py)
- [Kubernetes deployment](../model_service/k8s/deployment.yaml)
- [Kubernetes service](../model_service/k8s/service.yaml)
