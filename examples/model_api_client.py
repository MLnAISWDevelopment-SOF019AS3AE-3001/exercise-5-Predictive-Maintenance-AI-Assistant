"""Reference HTTP client for MCP model integration."""

import json
import os
import urllib.error
import urllib.request


def predict_machine_failure(
    machine_type: str,
    air_temperature: float,
    process_temperature: float,
    rotational_speed: float,
    torque: float,
    tool_wear: float,
) -> dict:

    base_url = os.environ.get(
        "MODEL_API_URL",
        "http://127.0.0.1:8005"
    ).rstrip("/")

    payload = {
        "type": machine_type,
        "air_temperature": air_temperature,
        "process_temperature": process_temperature,
        "rotational_speed": rotational_speed,
        "torque": torque,
        "tool_wear": tool_wear,
    }

    request = urllib.request.Request(
        f"{base_url}/predict",
        data=json.dumps(
            payload,
            allow_nan=False
        ).encode("utf-8"),
        headers={
            "Content-Type": "application/json"
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=10
        ) as response:
            return json.loads(response.read())

    except urllib.error.HTTPError as error:
        if error.code == 422:
            raise ValueError(
                "Invalid machine parameters: "
                + error.read().decode()
            ) from error

        raise RuntimeError(
            f"Model API returned HTTP {error.code}"
        ) from error

    except (urllib.error.URLError, TimeoutError) as error:
        raise RuntimeError(
            "Model service unavailable or timed out"
        ) from error


if __name__ == "__main__":
    result = predict_machine_failure(
        machine_type="L",
        air_temperature=300.5,
        process_temperature=310.2,
        rotational_speed=1500,
        torque=45.5,
        tool_wear=120,
    )

    print(json.dumps(result, indent=2))
