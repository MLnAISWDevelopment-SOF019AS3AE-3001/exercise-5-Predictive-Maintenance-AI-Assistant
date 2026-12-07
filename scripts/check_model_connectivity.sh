#!/bin/sh
# Run only after source identity is confirmed and the model policy is approved/applied.
# No credentials are printed; requests go only to the internal trained-model service.
set -eu

# Confirm the cluster; stop instead of testing an unintended cluster.
test "$(oc whoami --show-server)" = 'https://api.2.rahti.csc.fi:6443'

# Verify pod-exec permission before entering the actual MCP container.
test "$(oc auth can-i create pods/exec -n ml-ai-niroj-104)" = yes

# Wait for the existing deployment to be ready; this does not trigger a rollout.
oc -n ml-ai-niroj-104 rollout status deployment/exercise-5-mcp --timeout=120s

# Execute DNS, health and prediction checks in an actual MCP deployment pod.
oc -n ml-ai-niroj-104 exec -i deployment/exercise-5-mcp -c mcp -- python - <<'PY'
import json
import math
import os
import socket
import urllib.request

base = 'http://predictive-maintenance-model.soft-dev-proj.svc.cluster.local:8000'
assert os.environ.get('MODEL_API_URL', '').rstrip('/') == base, 'MODEL_API_URL does not match the reviewed service URL'
host = 'predictive-maintenance-model.soft-dev-proj.svc.cluster.local'
print('DNS addresses:', sorted({entry[4][0] for entry in socket.getaddrinfo(host, 8000, type=socket.SOCK_STREAM)}))

with urllib.request.urlopen(base + '/health', timeout=10) as response:
    health = json.load(response)
    print('GET /health:', response.status, health)
    assert health['status'] == 'healthy' and health['model_loaded'] is True

cases = [
    ('normal', dict(type='L', air_temperature=300.5, process_temperature=310.2,
                    rotational_speed=1500, torque=45.5, tool_wear=120), 0, 0.002121342094124959),
    ('high-risk', dict(type='L', air_temperature=303.5, process_temperature=310.0,
                       rotational_speed=1300, torque=65.0, tool_wear=240), 1, 0.9999998230512919),
]
for label, measurements, expected_class, expected_probability in cases:
    request = urllib.request.Request(base + '/predict', data=json.dumps(measurements).encode(),
                                     headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
        print('POST /predict', label, ':', response.status, result)
        assert result['prediction'] == expected_class
        assert math.isclose(result['failure_probability'], expected_probability, rel_tol=1e-8, abs_tol=1e-10)
        assert result['classification_threshold'] == 0.25
        assert result['model_name'] == 'gradient_boosting_optimized'
print('Actual MCP-pod model connectivity checks passed.')
PY
