# Enhanced backend deployment handover

These commands are prepared, not evidence of live teammate deployment. Run them
from an authorized account on `https://api.2.rahti.csc.fi:6443`. They reuse existing
`exercise-5-mcp` and `exercise-5-agent` resources in `ml-ai-niroj-104`.
The model stays in `soft-dev-proj`; no script changes it or its artifacts.

## Source confirmation and model access

Niroj first checks the cluster, namespace, deployment and actual pod labels:

```sh
oc whoami --show-server
oc project -q
oc get namespace ml-ai-niroj-104 --show-labels
oc -n ml-ai-niroj-104 get pods -l app=exercise-5-mcp --show-labels
oc -n ml-ai-niroj-104 get deployment exercise-5-mcp
oc -n ml-ai-niroj-104 get networkpolicies -o yaml
```

Confirm `app=exercise-5-mcp`, the namespace metadata label and any egress restrictions.
Only after that confirmation and policy-application approval, the model namespace
owner applies `model_service/k8s/networkpolicy.yaml`. Rollback deletes only
`allow-team-model-access`, leaving the two existing isolation policies intact.

```sh
oc --server=https://api.2.rahti.csc.fi:6443 apply -f model_service/k8s/networkpolicy.yaml
# Rollback, only if needed and approved:
oc --server=https://api.2.rahti.csc.fi:6443 -n soft-dev-proj delete networkpolicy allow-team-model-access
```

Niroj then runs `sh scripts/check_model_connectivity.sh`. This checks DNS, health
and both known predictions from an actual MCP deployment pod without using Aitta.

## Ordered deployment and rollback

From a clean checkout of the reviewed, pushed enhancement commit:

```sh
python3 scripts/deploy_rahti.py
python3 scripts/deploy_rahti.py --execute --source-confirmed \
  --commit "$(git rev-parse HEAD)" --snapshot-dir "$HOME/rahti-exercise5-rollback"
```

The first command is read-only. The second requires deployment authorization.
It checks permissions, existing services/secrets, Git source, root build context,
image outputs, URLs, active builds and inherited quota. It checks model connectivity
before mutation and saves previous deployment images, build sources and trigger
settings in the specified new directory. No secret contents enter that snapshot.
Review namespace LimitRanges as well; their ratio/default constraints may reject
builds even when aggregate quota has headroom.

Automatic build triggers and image deployment triggers are suspended before changing
sources. Builds and rollouts run sequentially: MCP first, then agent. Each build
must report the reviewed commit, an output digest matching its ImageStreamTag,
and amd64 architecture. Deployment images use that digest. MCP must expose both
tools before the enhanced agent rolls out. A failed operation stops the script;
inspect the build/pod status and logs and propose rollback before retrying.
Never delete unrelated workloads to make quota room.

```sh
python3 scripts/deploy_rahti.py --execute --source-confirmed \
  --rollback "$HOME/rahti-exercise5-rollback/rollback.json"
```

Rollback restores recorded images and build sources, agent first then MCP.
Automatic triggers intentionally remain suspended after deploy or rollback.
After successful live verification, review the saved trigger settings, reconcile
the ImageStream `latest` tags to the intended digests, and separately approve
restoring triggers. Restoring ConfigChange triggers may itself start builds.
Do not unpause triggers against unintended `latest` images.

## Limited live verification

```sh
python3 scripts/verify_rahti.py --execute-live > live-verification.jsonl
oc -n ml-ai-niroj-104 get deployments,pods,services,endpointslices
oc -n ml-ai-niroj-104 adm top pods
```

The verifier runs inside the existing agent pod. It reads existing credentials
there, never exports them, and checks the real Aitta URL before use. Three necessary
Aitta assessments cover normal, high-risk and multi-turn input. Other cases check
health, authentication refusal, missing values, scope refusal and model-alone
restrictions. Output contains sanitized responses, actual traces and latency.
An error is a failed verification; do not label it successful based on local mocks.
Review deployment logs without printing environment variables or secrets.

## Frontend connection handover

The full [agent API/local setup guide](../docs/agent_api_integration.md) is the
contract reference; [architecture](../docs/architecture.md) labels pending live paths.

No frontend source/deployment was present in the inspected repository. Frontend
location and connectivity are therefore unverified. Niroj/the frontend developer
must supply the namespace and server pod/deployment. From that actual server pod:

```sh
oc -n FRONTEND_NAMESPACE exec deployment/FRONTEND_DEPLOYMENT -- \
  python -c "import socket,urllib.request; h='exercise-5-agent.ml-ai-niroj-104.svc.cluster.local'; print(socket.getaddrinfo(h,8000)); print(urllib.request.urlopen('http://'+h+':8000/health',timeout=10).read().decode())"
```

Replace the two placeholders after identifying the frontend. If it has no Python,
use its existing HTTP client instead; do not install tools into the running pod.
Inspect frontend egress and agent ingress policies before proposing any narrow
exception. No public Route is required for server-to-server ClusterIP access.

For a Python-capable frontend server pod with `COURSE_PASSWORD` already configured
as a server-side secret, this checks the authenticated contract without printing it:

```sh
oc -n FRONTEND_NAMESPACE exec -i deployment/FRONTEND_DEPLOYMENT -- python - <<'PY'
import json, os, urllib.request
password = os.environ.get('COURSE_PASSWORD', '').strip()
assert password, 'Configure the frontend-server secret first; do not copy it into browser code'
request = urllib.request.Request(
    'http://exercise-5-agent.ml-ai-niroj-104.svc.cluster.local:8000/chat/query',
    data=json.dumps({'question': 'Explain maintenance', 'mode': 'model-alone'}).encode(),
    headers={'Content-Type': 'application/json', 'X-Course-Password': password})
with urllib.request.urlopen(request, timeout=30) as response:
    body = json.load(response)
    assert response.status == 200 and set(body) == {'answer', 'mode', 'trace'}
    print('Authenticated frontend-server to agent contract check passed')
PY
```

Agent URL: `http://exercise-5-agent.ml-ai-niroj-104.svc.cluster.local:8000`.
Endpoint: `POST /chat/query`; header: `X-Course-Password` from frontend-server
secret configuration. Never embed the course password in browser JavaScript.
Browser-to-ClusterIP calls do not work; use the frontend's server proxy. No CORS
support is configured for a direct cross-origin browser API connection.

Request fields: required `question` string (1–4000 characters); optional `mode`
(`estimate` default or `model-alone`); optional `history` array (default empty,
maximum 20 messages). Each history message contains only `role` (`user` or
`assistant`) and nonempty `content` (maximum 4000 characters); total history content
is capped at 20000 characters. Extra fields and invalid types/roles are rejected.
Send the current question separately, not duplicated in history. Only prior user
messages establish measurements. Use `Correction:` to resolve conflicting values
and `New machine assessment:` to reset collected measurements.

Response remains `{answer, mode, trace}`. Each trace entry contains `tool`,
`arguments`, `result` (text, JSON for successful tool outputs) and `is_error`.
Render the answer as text and treat traces as untrusted display data. An HTTP 200
may contain a clarification or failed-tool answer; check `trace[].is_error`.
HTTP 401 means incorrect/missing password; 422 means invalid request; 503 means
missing backend credential configuration; 502 means a dependency request failed.
The backend's `/openapi.json` is the authoritative machine-readable schema.

Legacy `{question, mode}` clients remain compatible. Complete browser integration
is not verified until the actual frontend server path and secret handling pass.
