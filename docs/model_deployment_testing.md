# Model Deployment and Production Testing

## 1. Overview

The predictive maintenance inference API was successfully deployed
to CSC Rahti and tested on 6 December 2026.

The deployment serves the selected optimized Gradient Boosting model
through a FastAPI REST API.

## 2. Deployment Configuration

| Property | Value |
|---|---|
| Platform | CSC Rahti (OpenShift) |
| Namespace | soft-dev-proj |
| Deployment | predictive-maintenance-model |
| Service | predictive-maintenance-model |
| Service type | ClusterIP |
| Replicas | 1 |
| Container port | 8000 |
| Architecture | Linux AMD64 |
| API version | 1.0.0 |
| Model | gradient_boosting_optimized |
| Classification threshold | 0.25 |
| CPU request | 100m |
| CPU limit | 500m |
| Memory request | 256 MiB |
| Memory limit | 512 MiB |

Container image:

ghcr.io/samir-bk/predictive-maintenance-inference:v1-amd64

Pinned image index digest:

sha256:ea3c2f6c94ce3ccb923932584addafaa1084ecfc13ad152e96ace13e5c820e0e

Verified Linux AMD64 runtime manifest digest:

sha256:96926b5738e6976bc97fc1b399e973a99022e00b41f7a609c71ef10e96ee1064

## 3. Deployment Security

The deployment uses the following security controls:

- Non-root container execution.
- Arbitrary UID assigned by OpenShift.
- Privilege escalation disabled.
- Read-only root filesystem.
- All Linux capabilities dropped.
- Service account token automount disabled.
- Rahti restricted security context constraints.
- Rahti-managed seccomp profile.
- No application secrets required for inference.
- Internal ClusterIP service without a public Route.

## 4. API Connectivity

The API was tested through authenticated Kubernetes port forwarding.

Local test address:

http://127.0.0.1:8007

Internal service address:

http://predictive-maintenance-model.soft-dev-proj.svc.cluster.local:8000

Same-namespace service connectivity was verified from another
running application pod.

Cross-namespace connectivity remains pending until teammate
namespaces and application deployments are available.

## 5. Health and API Documentation

| Test | Result |
|---|---|
| GET /health | HTTP 200 |
| Model loaded | true |
| GET /docs | HTTP 200 |
| GET /openapi.json | Successful |
| OpenAPI version | 3.1.0 |
| API endpoints | 2 |
| OpenAPI schemas | 5 |

The API exposes GET /health and POST /predict.

## 6. Functional Prediction Testing

### Normal Machine

Input:

- Product type: L
- Air temperature: 300.5 K
- Process temperature: 310.2 K
- Rotational speed: 1500 RPM
- Torque: 45.5 Nm
- Tool wear: 120 minutes

Result:

- HTTP status: 200
- Prediction: 0
- Failure probability: 0.002121342094124959
- Classification threshold: 0.25

### High-Risk Machine

Input:

- Product type: L
- Air temperature: 303.5 K
- Process temperature: 310.0 K
- Rotational speed: 1300 RPM
- Torque: 65.0 Nm
- Tool wear: 240 minutes

Result:

- HTTP status: 200
- Prediction: 1
- Failure probability: 0.9999998230512919
- Classification threshold: 0.25

Both functional prediction tests passed.

## 7. Invalid Input Validation

The deployed API successfully rejected all 13 invalid requests
with HTTP 422 responses.

| Test | Result |
|---|---|
| Invalid machine type | Passed |
| Negative air temperature | Passed |
| Negative process temperature | Passed |
| Negative rotational speed | Passed |
| Negative torque | Passed |
| Negative tool wear | Passed |
| Incorrect data type | Passed |
| Unexpected field | Passed |
| Missing required field | Passed |
| NaN value | Passed |
| Positive infinity | Passed |
| Negative infinity | Passed |
| Empty request object | Passed |

Total: 13/13 passed.

The application remained healthy after validation testing.

## 8. Local and Cloud Prediction Consistency

Five identical input scenarios were tested against both the local
Docker container and the deployed Rahti container.

| Scenario | Prediction | Failure probability | Exact match |
|---|---:|---:|---|
| Normal machine | 0 | 0.002121342094124959 | Yes |
| High-risk machine | 1 | 0.9999998230512919 | Yes |
| Medium-quality product | 0 | 0.0021943676504508017 | Yes |
| High-quality product | 0 | 0.0021943676504508017 | Yes |
| New cutting tool | 0 | 0.002121342094124959 | Yes |

All five complete JSON response dictionaries matched exactly.

## 9. Concurrent Request Testing

The cloud API was tested with 200 HTTP requests using four
concurrent workers.

The workload contained 100 normal and 100 high-risk predictions.

| Metric | Result |
|---|---:|
| Total requests | 200 |
| Concurrent workers | 4 |
| Successful requests | 200 |
| Failed requests | 0 |
| Normal predictions passed | 100/100 |
| High-risk predictions passed | 100/100 |
| Success rate | 100% |
| Total duration | 8.91 s |
| Successful throughput | 22.45 requests/s |
| Average latency | 177.33 ms |
| Median latency | 144.25 ms |
| Minimum latency | 68.88 ms |
| Maximum latency | 371.05 ms |
| P95 latency | 345.68 ms |
| P99 latency | 369.00 ms |

Every successful response matched the expected classification,
failure probability, threshold and model name.

## 10. Resource Consumption

| Resource | Before test | After test | Limit |
|---|---:|---:|---:|
| CPU | 5m | 33m | 500m |
| Memory | 124 MiB | 127 MiB | 512 MiB |
| Container restarts | 0 | 0 | N/A |

Post-test memory usage was approximately 24.8% of the configured
memory limit.

Post-test CPU usage was approximately 6.6% of the configured
CPU limit.

These measurements are resource snapshots, not peak usage.

## 11. Local and Cloud Performance Comparison

| Metric | Local Docker | CSC Rahti |
|---|---:|---:|
| Requests | 200 | 200 |
| Concurrent workers | 4 | 4 |
| Successful requests | 200 | 200 |
| Success rate | 100% | 100% |
| Total duration | 2.07 s | 8.91 s |
| Throughput | 96.85 req/s | 22.45 req/s |
| Average latency | 41.21 ms | 177.33 ms |
| Median latency | 20.56 ms | 144.25 ms |
| Maximum latency | 165.99 ms | 371.05 ms |
| Post-test memory | 171.9 MiB | 127 MiB |
| Restarts | 0 | 0 |

The local test used normal inputs only, while the cloud test
used a mixture of normal and high-risk inputs.

Cloud measurements include network and Kubernetes port-forwarding
overhead. This comparison is observational rather than a
controlled performance benchmark.

## 12. Final Deployment Stability

Final infrastructure inspection confirmed:

- Pod status: Running.
- Container readiness: 1/1.
- Container started: true.
- Restart count: 0.
- Previous container state: empty.
- All pod conditions: True.
- Deployment rollout: successful.
- Post-test health endpoint: HTTP 200.
- No matching errors, exceptions, tracebacks or HTTP 5xx
  responses in the inspected application logs.
- Correct pinned container image running.

One historical startup probe warning reported a connection
refusal during initial startup. The application subsequently
became healthy without restarting.

## 13. Cluster Resource Quota

| Resource | Used | Hard limit |
|---|---:|---:|
| CPU limits | 2750m | 4000m |
| Memory limits | 7 GiB | 16 GiB |
| Pods | 6 | 100 |
| Image streams | 10 | 20 |
| Persistent volume claims | 1 | 5 |
| Persistent storage requests | 1 GiB | 100 GiB |
| Ephemeral storage limits | 0 | 5 GiB |

The quota is shared across the associated project namespaces.

## 14. Limitations and Remaining Integration

- Load testing was limited to 200 requests and four workers.
- Maximum throughput and long-term stability were not established.
- Resource snapshots do not establish peak resource consumption.
- Prediction probabilities are model estimates, not guarantees.
- The model was trained using a synthetic predictive maintenance
  dataset and has not been validated on real industrial equipment.
- Cross-namespace access requires teammate deployment information.
- End-to-end AI agent and frontend integration remain separate tasks.
- Swagger endpoint availability was verified through HTTP;
  browser rendering was not independently confirmed.

## 15. Conclusion

The optimized Gradient Boosting model was successfully deployed
to CSC Rahti.

The deployed inference API passed functional prediction testing,
invalid input validation, local-to-cloud consistency checks and
concurrent request testing.

The application remained healthy with zero container restarts
throughout the observed testing period.

The model service is operational and ready for the next stage
of AI agent integration, subject to network access configuration.
