"""Local-only model and OpenAI-protocol fixtures; never contacts external services."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from api.guardrails import collect_measurements


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Do not log request bodies, passwords or headers.

    def send_json(self, status, payload):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.send_json(200, {"status": "mock-only"})

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/predict":
            if payload["torque"] == 999:
                return self.send_json(503, {"detail": "intentional mock failure"})
            high = payload["torque"] >= 60
            return self.send_json(200, {
                "prediction": int(high), "failure_probability": 0.9999 if high else 0.0021,
                "classification_threshold": 0.25, "model_name": "container-mock-model",
            })
        if self.path != "/openai/v1/chat/completions":
            return self.send_json(404, {})
        tool_messages = [m for m in payload["messages"] if m["role"] == "tool"]
        if tool_messages:
            predicted = json.loads(tool_messages[-1]["content"])
            name, arguments = "calculate_maintenance_priority", {"failure_probability": predicted["failure_probability"]}
        else:
            users = [m["content"] for m in payload["messages"] if m["role"] == "user"]
            text = users[-1]
            if "Backend-validated" in text:
                text = text[text.index("{"):]
            name, arguments = "predict_machine_failure", collect_measurements(text).model_dump()
        self.send_json(200, {
            "id": "mock-completion", "object": "chat.completion", "created": 0,
            "model": "local-mock", "choices": [{"index": 0, "finish_reason": "tool_calls", "message": {
                "role": "assistant", "content": None, "tool_calls": [{
                    "id": "mock-" + name, "type": "function",
                    "function": {"name": name, "arguments": json.dumps(arguments)},
                }],
            }}],
        })


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
