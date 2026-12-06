# Teammate Deployment and Integration Guide

## 1. Current Model Service Status

The predictive maintenance model service is operational
on CSC Rahti.

Completed components:

- Dataset preparation and preprocessing.
- Model training and hyperparameter optimization.
- MLflow experiment tracking.
- Kubeflow training pipeline.
- Final holdout evaluation.
- FastAPI inference service.
- Docker image publishing.
- CSC Rahti deployment.
- Functional and concurrent request testing.
- Reference HTTP client.

The MCP server and AI agent can consume the model through
its REST API.

## 2. Required Repository Files

The ML implementation provides:

- docs/model_api_integration.md
- docs/model_evaluation.md
- docs/model_deployment_testing.md
- examples/model_api_client.py
- model_service/k8s/deployment.yaml
- model_service/k8s/service.yaml

These files are available on the feature/ml branch until
the remaining ML contributions are merged into main.

## 3. Local Development

The inference image is publicly available on GitHub
Container Registry.

Pull the image:

```bash
docker pull --platform linux/amd64 \
  ghcr.io/samir-bk/predictive-maintenance-inference:v1-amd64
```

Start the container:

```bash
docker run -d \
  --name predictive-maintenance-model-dev \
  --platform linux/amd64 \
  --memory=512m \
  --cpus=0.5 \
  -p 127.0.0.1:8005:8000 \
  ghcr.io/samir-bk/predictive-maintenance-inference:v1-amd64
```

If port 8005 is already occupied, use another available
host port and update MODEL_API_URL accordingly.

Check model availability:

```bash
curl -fsS http://127.0.0.1:8005/health
```

Expected response:

```json
{
  "status": "healthy",
  "model_loaded": true,
  "model_name": "gradient_boosting_optimized"
}
```

The image includes the trained model and metadata.
No MLflow credentials, dataset downloads or model
retraining are required.

## 4. Test the Reference Client

From the repository root:

```bash
MODEL_API_URL=http://127.0.0.1:8005 \
python examples/model_api_client.py
```

Expected prediction: 0.

The reference client uses only Python standard library
dependencies.

The MCP developer can adapt the predict_machine_failure
function and register it using the chosen MCP framework.

The reference client is not a standalone MCP server.

## 5. Container-to-Container Development

If both the MCP server and model service run in Docker,
place them on a shared Docker network.

Create the network:

```bash
docker network create predictive-maintenance-net
```

Connect the existing model container:

```bash
docker network connect predictive-maintenance-net \
  predictive-maintenance-model-dev
```

The MCP container must also join this network.

Configure the MCP container with:

MODEL_API_URL=http://predictive-maintenance-model-dev:8000

Do not use localhost to reach another Docker container.

## 6. CSC Rahti Integration

The existing model deployment is hosted in:

- Cluster: api.2.rahti.csc.fi:6443
- Namespace: soft-dev-proj
- Deployment: predictive-maintenance-model
- Service: predictive-maintenance-model
- Service type: ClusterIP
- Port: 8000

Internal service URL:

http://predictive-maintenance-model.soft-dev-proj.svc.cluster.local:8000

The model service does not have a public Route.

Same-namespace connectivity has been verified.

Cross-namespace access is not yet configured or verified.

## 7. Required Teammate Deployment Information

Before configuring cross-namespace access, provide:

- Rahti cluster address.
- Kubernetes namespace.
- MCP deployment name.
- MCP pod labels.
- Confirmation that the MCP deployment is running.

Useful inspection commands:

```bash
oc whoami --show-server
oc project -q
oc get deployments
oc get pods --show-labels
oc get networkpolicy
```

The ML developer will configure narrowly scoped ingress
access to the model service once the consuming namespace
and pod labels are known.

Existing namespace isolation policies must not be removed.

The consuming namespace may also require an appropriate
egress policy.

If the applications are hosted on different clusters,
an alternative connectivity arrangement is required.

## 8. MCP Deployment Configuration

After network access is configured, set the following
environment variable in the MCP deployment:

```yaml
env:
  - name: MODEL_API_URL
    value: "http://predictive-maintenance-model.soft-dev-proj.svc.cluster.local:8000"
```

The MCP server should use this environment variable to
construct its prediction endpoint.

The agent and frontend should not need direct access
to the model service.

## 9. Cross-Namespace Connectivity Verification

After the network policy is configured, test connectivity
from the actual MCP application pod.

Replace MCP_DEPLOYMENT with the real deployment name.

```bash
oc exec deployment/MCP_DEPLOYMENT -- python -c \
"import os, urllib.request; print(urllib.request.urlopen(os.environ['MODEL_API_URL'] + '/health', timeout=10).read().decode())"
```

This command assumes the MCP container includes Python.

Expected result:

```json
{
  "status": "healthy",
  "model_loaded": true,
  "model_name": "gradient_boosting_optimized"
}
```

A successful health check must be followed by an actual
prediction request from the consuming application.

Cross-namespace integration is complete only after both
requests succeed from the intended MCP pod.

## 10. Integration Responsibilities

Model service:

- Validate numerical and categorical inputs.
- Apply the trained preprocessing pipeline.
- Generate machine failure predictions.
- Apply the selected classification threshold.
- Return structured JSON results.

MCP and AI agent:

- Collect all six required input features.
- Call the deployed prediction endpoint.
- Handle validation and connectivity errors.
- Use actual model results in generated responses.
- Implement the additional tool and application guardrails.

Frontend:

- Provide the user interaction interface.
- Communicate with the AI agent.
- Display the agent response.

These are component responsibilities rather than a
replacement for the team's agreed task allocation.

## 11. Integration Acceptance Checklist

- [ ] MCP server can reach the model service.
- [ ] Normal prediction returns class 0.
- [ ] High-risk prediction returns class 1.
- [ ] Invalid inputs are handled correctly.
- [ ] Service failures are reported honestly.
- [ ] AI agent calls the prediction tool when required.
- [ ] AI agent uses the actual returned prediction.
- [ ] Missing machine parameters are requested.
- [ ] Out-of-scope requests are declined.
- [ ] Additional tool works correctly.
- [ ] Frontend and agent work end to end.

## 12. Local Development Cleanup

When local testing is finished:

```bash
docker stop predictive-maintenance-model-dev
docker rm predictive-maintenance-model-dev
```

These commands remove only the local development container.

They do not affect the deployed CSC Rahti model service.

## 13. Related Documentation

- [API integration guide](model_api_integration.md)
- [Model evaluation](model_evaluation.md)
- [Production testing](model_deployment_testing.md)
- [Reference HTTP client](../examples/model_api_client.py)
