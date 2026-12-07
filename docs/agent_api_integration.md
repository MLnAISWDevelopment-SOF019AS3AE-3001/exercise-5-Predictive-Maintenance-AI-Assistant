# Agent API integration and local verification

## Status and addresses

The enhanced backend is implemented and locally verified. Enhanced Rahti agent/MCP,
cross-namespace model access, real Aitta and frontend integration remain pending.
The internal target URL below comes from repository manifests, not a confirmed
enhanced deployment. No public agent URL is available in this documentation.

- Agent target: `http://exercise-5-agent.ml-ai-niroj-104.svc.cluster.local:8000`
- Local agent example: `http://127.0.0.1:8001`
- MCP target: `http://exercise-5-mcp:8000/mcp` from the teammate namespace.
- Model target and six-field contract: [model API guide](model_api_integration.md).

Use a frontend **server-side proxy**. Keep the course password in server-side secret
configuration, never in browser JavaScript. ClusterIP DNS is not browser-public;
the agent has no cross-origin browser CORS configuration. Frontend source and its
deployment are not present in this checkout, so integration remains unverified.

## Request contract

`POST /chat/query`, `Content-Type: application/json`, header `X-Course-Password`.
Password comparison uses the configured `COURSE_PASSWORD`; there is no user/session
database. Transport protection is the deployment's responsibility; the internal
service URL uses HTTP. `GET /health` is unauthenticated and reports process health,
not an end-to-end Aitta/MCP readiness guarantee. `/openapi.json` exposes the schema.

| Field | Type/default | Validation |
|---|---|---|
| `question` | Required string | 1–4000 characters after whitespace trimming; strict string type |
| `mode` | String, default `estimate` | `estimate` or `model-alone` |
| `history` | Array, default `[]` | At most 20 messages; omit or send `[]`, not `null` |
| History `role` | Required string | Only `user` or `assistant`; system/developer/tool roles rejected |
| History `content` | Required string | Nonempty after trimming; maximum 4000 raw characters |

Total raw history content is limited to 20000 characters, including whitespace.
Unexpected request/message fields and invalid types are rejected. Send only prior
messages in history; do not duplicate the current question there or send tool objects.
No server-side history is retained between requests. The frontend chooses which
prior messages to send within these limits; never silently truncate a machine reset
or correction and then assume the remaining history establishes the same machine.

Legacy requests still work:

```json
{"question": "Explain predictive maintenance", "mode": "model-alone"}
```

Multi-turn assessment request:

```json
{
  "question": "Rotational speed is 1500 RPM, torque is 45.5 Nm and tool wear is 120 minutes.",
  "mode": "estimate",
  "history": [
    {"role": "user", "content": "Machine type L, air temperature 300.5 K, process temperature 310.2 K."},
    {"role": "assistant", "content": "Please provide rotational speed, torque and tool wear."}
  ]
}
```

Only user messages establish measurements. Compatible partial user inputs combine
and the complete set must pass the shared `PredictionRequest`. Natural language
supports explicit labels and units, optional `is`, `:` or `=`, comma/semicolon
separators and `and`. JSON uses the model's canonical field names and units.
Unrecognized prose, ambiguous units and duplicate fields require clarification.

Different values are not silently overwritten: use `Correction: torque 45.5 Nm`.
Start another machine with `New machine assessment:` followed by its measurements;
previous values are discarded. Unclear identity or ambiguous historical measurements
can require a fresh reset. An unstated machine switch cannot be inferred. There is
no automatic Celsius conversion or guessing of missing parameters.

Historical assistant measurements/predictions are never trusted; raw assistant
history is not forwarded to the LLM. Every new assessment needs a successful model
call in the current request. `model-alone` has no tools and cannot assess a machine.

## Response contract and traces

HTTP 200 returns:

```json
{
  "answer": "Please provide the missing measurements: rotational speed (RPM), tool wear (minutes). I cannot guess values or units.",
  "mode": "estimate",
  "trace": []
}
```

That exact clarification follows `question: "torque 45.5 Nm"` with the first user
message from the multi-turn example in history. Responses contain only `answer`
(string), `mode` (string) and `trace` (array). Each trace entry has:

| Trace field | Type | Meaning |
|---|---|---|
| `tool` | String | Requested/executed tool name |
| `arguments` | Object | Actual call arguments or rejected argument object |
| `result` | String | Actual tool text when available; JSON text on successful calls, error text otherwise |
| `is_error` | Boolean | Whether tool execution/result validation failed |

Successful assessment traces contain prediction followed by maintenance. The first
result is the existing model response. The second includes `failure_probability`,
`priority`, `recommended_action`, `inspection_recommended` and `explanation`.
The maintenance argument must exactly equal the current successful prediction's
probability. A clarification/general response has an empty trace. Tool failures or
step-limit answers may have partial traces. The four-round loop can repeat a
validated prediction before reaching the limit; do not assume every trace has two
entries or that an HTTP 200 guarantees a completed assessment.

Render the answer as text. Treat trace content as untrusted display data; do not
render arbitrary tool text as executable HTML. Parse JSON only when the relevant
entry succeeded. [Tools and exact priority bands](../README.md#tools) distinguish
the model's classification threshold from educational maintenance priorities.

## Normal and high-risk assessment examples

These responses are reproduced from the recorded local container test: **actual
trained model, mocked LLM**. They are not live Aitta or enhanced Rahti responses.
Both tools ran through MCP and the exact model probability reached maintenance.

### Normal

Request:

```json
{
  "question": "{\"type\": \"L\", \"air_temperature\": 300.5, \"process_temperature\": 310.2, \"rotational_speed\": 1500, \"torque\": 45.5, \"tool_wear\": 120}",
  "mode": "estimate"
}
```

<details>
<summary>Recorded local response and actual execution trace</summary>

```json
{
  "answer": "Model classification: normal (0). Model-estimated failure probability: 0.002121342094124959. Returned classification threshold: 0.25. Maintenance priority: LOW. Continue routine monitoring. Inspection recommended: no. The supplied failure probability is below 0.10. These priority bands are illustrative educational rules, not scientifically validated industrial safety thresholds. They do not establish machine safety or predict an exact failure time. This is an educational estimate from a model trained on synthetic AI4I data. Its probability is not a calibrated real-world failure risk. It cannot establish machine safety, predict an exact failure time or estimate remaining useful life.",
  "mode": "estimate",
  "trace": [
    {
      "tool": "predict_machine_failure",
      "arguments": {
        "type": "L",
        "air_temperature": 300.5,
        "process_temperature": 310.2,
        "rotational_speed": 1500.0,
        "torque": 45.5,
        "tool_wear": 120.0
      },
      "result": "{\"prediction\": 0, \"failure_probability\": 0.002121342094124959, \"classification_threshold\": 0.25, \"model_name\": \"gradient_boosting_optimized\"}",
      "is_error": false
    },
    {
      "tool": "calculate_maintenance_priority",
      "arguments": {
        "failure_probability": 0.002121342094124959
      },
      "result": "{\n  \"failure_probability\": 0.002121342094124959,\n  \"priority\": \"LOW\",\n  \"recommended_action\": \"Continue routine monitoring.\",\n  \"inspection_recommended\": false,\n  \"explanation\": \"The supplied failure probability is below 0.10. These priority bands are illustrative educational rules, not scientifically validated industrial safety thresholds. They do not establish machine safety or predict an exact failure time.\"\n}",
      "is_error": false
    }
  ]
}
```

</details>

### High-risk

Request:

```json
{
  "question": "{\"type\": \"L\", \"air_temperature\": 303.5, \"process_temperature\": 310.0, \"rotational_speed\": 1300, \"torque\": 65.0, \"tool_wear\": 240}",
  "mode": "estimate"
}
```

<details>
<summary>Recorded local response and actual execution trace</summary>

```json
{
  "answer": "Model classification: failure-related (1). Model-estimated failure probability: 0.9999998230512919. Returned classification threshold: 0.25. Maintenance priority: CRITICAL. Request prompt assessment by a qualified maintenance technician. Inspection recommended: yes. The supplied failure probability is 0.75 to 1.00. These priority bands are illustrative educational rules, not scientifically validated industrial safety thresholds. They do not establish machine safety or predict an exact failure time. This is an educational estimate from a model trained on synthetic AI4I data. Its probability is not a calibrated real-world failure risk. It cannot establish machine safety, predict an exact failure time or estimate remaining useful life.",
  "mode": "estimate",
  "trace": [
    {
      "tool": "predict_machine_failure",
      "arguments": {
        "type": "L",
        "air_temperature": 303.5,
        "process_temperature": 310.0,
        "rotational_speed": 1300.0,
        "torque": 65.0,
        "tool_wear": 240.0
      },
      "result": "{\"prediction\": 1, \"failure_probability\": 0.9999998230512919, \"classification_threshold\": 0.25, \"model_name\": \"gradient_boosting_optimized\"}",
      "is_error": false
    },
    {
      "tool": "calculate_maintenance_priority",
      "arguments": {
        "failure_probability": 0.9999998230512919
      },
      "result": "{\n  \"failure_probability\": 0.9999998230512919,\n  \"priority\": \"CRITICAL\",\n  \"recommended_action\": \"Request prompt assessment by a qualified maintenance technician.\",\n  \"inspection_recommended\": true,\n  \"explanation\": \"The supplied failure probability is 0.75 to 1.00. These priority bands are illustrative educational rules, not scientifically validated industrial safety thresholds. They do not establish machine safety or predict an exact failure time.\"\n}",
      "is_error": false
    }
  ]
}
```

</details>

## Error responses

| HTTP status | Meaning |
|---|---|
| 401 | Missing or incorrect `X-Course-Password` |
| 422 | Invalid API request/history schema; FastAPI returns `detail` validation entries |
| 503 | Course password or Aitta key is not configured in the agent |
| 502 | Aitta request or MCP connection/request failed, or required tools were not advertised |
| 200 with failure answer | Tool validation/execution failed or round limit reached; inspect `trace[].is_error` |

Invalid measurement text normally produces a clarification with HTTP 200; it is
distinct from malformed API JSON/history (422). A failed tool is never interpreted
as a healthy/normal prediction. The current agent opens configured dependencies
before running a turn, so even a general request can encounter MCP/configuration
errors; avoiding prediction calls is not a guarantee of zero dependency connection.
Do not blindly retry live LLM requests without reviewing latency and usage.

## Local setup

Use Python 3.12.16 and the separate `predictive-agent` environment. If it does not
exist, create it; otherwise activate it without recreating existing environments:

```sh
CONDA_NO_PLUGINS=true conda create -n predictive-agent python=3.12.16 pip --solver classic
conda activate predictive-agent
python -m pip install -r requirements-agent-test.txt
python -m pip check
```

The create command disables optional Conda plugins for that invocation because the
existing base environment had plugin/Pydantic incompatibilities. It does not change
base or the existing ML/KFP environments.

Runtime files pin MCP 2.3.0, Pydantic 2.14.4, FastAPI 0.165.2, OpenAI 3.65.0,
HTTPX 0.29.0 (MCP model client), HTTPX2 2.18.0 and Uvicorn 0.55.0 (agent).
The backend test entry point adds pytest 9.2.0. These are direct dependency pins,
not a complete transitive/hash lock. The SDK middleware interface is provisional;
upgrades require the raw-input/transport tests. Do not mix backend dependencies
into `predictive-maintenance` or `predictive-kfp`.

For native processes, run the existing inference image on local port 8005 as
described in the [model guide](model_api_integration.md). In one terminal:

```sh
conda activate predictive-agent
MODEL_API_URL=http://127.0.0.1:8005 python -m mcp_server.server
```

MCP listens on port 8000. In another terminal, with `AITTA_API_KEY` and
`COURSE_PASSWORD` securely provisioned in the server environment:

```sh
conda activate predictive-agent
MCP_URL=http://127.0.0.1:8000 python -m uvicorn api.main:app --host 127.0.0.1 --port 8001
```

This process setup uses real Aitta when an assessment is submitted. Do not run it
as a mock demonstration. For an offline, reproducible path use the Docker suite
below; it supplies a local mock LLM and never calls Aitta.

An authenticated local client can use `getpass` without printing its password:

```python
import getpass, json, urllib.request
password = getpass.getpass("Course password: ")
request = urllib.request.Request(
    "http://127.0.0.1:8001/chat/query",
    data=json.dumps({"question": "Explain maintenance", "mode": "model-alone"}).encode(),
    headers={"Content-Type": "application/json", "X-Course-Password": password})
with urllib.request.urlopen(request, timeout=30) as response:
    print(json.load(response))
```

## Testing

From the repository root in `predictive-agent`, run the backend suite explicitly
so ML modules are not collected into the wrong environment:

```sh
python -m pytest -q tests/test_agent.py tests/test_conversation_history.py tests/test_maintenance_priority.py tests/test_mcp_prediction.py tests/test_mcp_integration.py tests/test_rahti_operations.py
```

Build only the backend images, with repository-root context and service-specific
Docker exclusions. These commands do not push images:

```sh
docker build --platform linux/amd64 -f api/Dockerfile -t predictive-agent:phase5-local .
docker build --platform linux/amd64 -f mcp_server/Dockerfile -t predictive-mcp:phase5-local .
```

The opt-in container suite expects the existing inference image under the local
tag `predictive-maintenance-inference:v1-amd64`. If absent, pull the public image
and create that local tag; do not overwrite an existing image or rebuild the model:

```sh
docker pull --platform linux/amd64 ghcr.io/samir-bk/predictive-maintenance-inference:v1-amd64
# Only if the required local tag is absent:
docker tag ghcr.io/samir-bk/predictive-maintenance-inference:v1-amd64 predictive-maintenance-inference:v1-amd64
RUN_CONTAINER_TESTS=1 python -m pytest -q tests/test_container_backend.py
```

The fixture starts uniquely named local containers and a network, uses a mocked
LLM, checks both mock and actual trained-model responses, then removes only its own
containers/network. It preserves existing images and containers. Skipping this
opt-in suite is not a passing container test. Loopback-port and Docker permissions
are needed. Full network/Aitta production behavior is not established by these tests.

Run the original ML tests separately in the original environment:

```sh
CONDA_NO_PLUGINS=true conda run -n predictive-maintenance python -m pytest -q tests/test_preprocessing.py tests/test_model_service.py tests/test_evaluation.py tests/test_artifacts.py tests/test_evaluate_final.py tests/test_inference.py
```

The verified baseline is 314 backend/operational + 12 container + 76 ML = 402 tests.
For authorized live deployment, rollback, trigger reconciliation and frontend-pod
connectivity commands, use [OPERATIONS](../openshift/OPERATIONS.md), not local mocks.
