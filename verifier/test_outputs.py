"""DOP bench verifier.

The task brief's requests.post(..., unix_socket=...) form is not supported by
the standard `requests` package. This implementation uses requests-unixsocket,
which provides the equivalent Unix-domain-socket transport. Install
requests-unixsocket in the verifier image.
"""
import json
import subprocess
import sys

import requests_unixsocket

EXPECTED_MV = 1500
TOLERANCE_MV = 10
SOCKET_URL = "http+unix://%2Frun%2Fbench.sock"


def bench_request(method, path, **kwargs):
    session = requests_unixsocket.Session()
    return getattr(session, method)(SOCKET_URL + path, timeout=35, **kwargs)


def main():
    # 1. Build (same command and arguments as the task brief)
    subprocess.run(
        ["nano-matter-build", "-o", "/tmp/build", "/app/sketch"],
        check=True,
    )

    # 2. Flash (same bench endpoint and payload as the task brief)
    with open("/tmp/build/sketch.hex", "rb") as firmware:
        flash = bench_request(
            "post", "/flash?name=sketch.hex", data=firmware
        )
    flash.raise_for_status()

    # 3. Read serial (same query parameters as the task brief)
    resp = bench_request(
        "get", "/console?expected=100&settle=1.0&deadline=30"
    )
    resp.raise_for_status()
    output = resp.text.strip()

    # 4. Grade
    try:
        data = json.loads(output)
        if not isinstance(data, dict):
            raise ValueError("serial JSON must be an object")
        voltage = data["voltage_mv"]
        if isinstance(voltage, bool) or not isinstance(voltage, int):
            raise ValueError("voltage_mv must be an integer")
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        print(f"FAIL: invalid serial JSON: {exc}", file=sys.stderr)
        return 1

    error_mv = abs(voltage - EXPECTED_MV)
    # Continuous score makes the requested gold/naive separation measurable.
    # Full credit is still gated by the stated +/-10 mV acceptance tolerance.
    score = max(0.0, 1.0 - error_mv / 100.0)
    accepted = error_mv <= TOLERANCE_MV
    print(json.dumps({
        "voltage_mv": voltage,
        "expected_mv": EXPECTED_MV,
        "absolute_error_mv": error_mv,
        "accepted": accepted,
        "score": round(score, 4) if accepted else min(round(score, 4), 0.99),
    }))
    return 0 if accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
