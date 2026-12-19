"""DOP real-hardware verifier with an optional local fixture mode.
Normal mode builds the MODEL-SUBMITTED sketch, flashes the generated HEX to
/run/bench.sock, reads serial output, and scores voltage_mv against gold.py's
expected value. Set DOP_FIXTURE_OUTPUT to a text file to exercise the same
JSON/scoring logic offline without the toolchain or physical bench.
"""
from __future__ import annotations
import glob, json, os, subprocess, sys
from pathlib import Path
from typing import Any

EXPECTED_MV = 1500
SCORE_SCALE_MV = 100.0
SOCKET_URL = "http+unix://%2Frun%2Fbench.sock"

def parse_and_score(output: str) -> dict[str, Any]:
    data = json.loads(output.strip())
    if not isinstance(data, dict):
        raise ValueError("serial output must be a JSON object")
    voltage = data.get("voltage_mv")
    if isinstance(voltage, bool) or not isinstance(voltage, int):
        raise ValueError("voltage_mv must be an integer")
    error = abs(voltage - EXPECTED_MV)
    return {"voltage_mv": voltage, "expected_mv": EXPECTED_MV,
            "absolute_error_mv": error,
            "score": round(max(0.0, 1.0 - error / SCORE_SCALE_MV), 4)}

def find_sketch_dir() -> str:
    for candidate in (Path("/app/sketch"), Path.cwd()):
        if candidate.is_dir() and any(candidate.glob("*.ino")):
            return str(candidate)
    return "/app/sketch"

def read_bench_output() -> str:
    import requests_unixsocket
    session = requests_unixsocket.Session()
    build_dir = "/tmp/build"
    subprocess.run(["nano-matter-build", "-o", build_dir, find_sketch_dir()],
                   check=True, timeout=60)
    hex_files = sorted(glob.glob(os.path.join(build_dir, "*.hex")))
    if not hex_files:
        raise FileNotFoundError(f"no .hex firmware found in {build_dir}")
    hex_file = hex_files[0]
    with open(hex_file, "rb") as firmware:
        response = session.post(
            SOCKET_URL + "/flash?name=" + os.path.basename(hex_file),
            data=firmware, timeout=35)
    response.raise_for_status()
    response = session.get(
        SOCKET_URL + "/console?expected=100&settle=1.0&deadline=30",
        timeout=35)
    response.raise_for_status()
    return response.text

def main() -> int:
    try:
        fixture = os.environ.get("DOP_FIXTURE_OUTPUT")
        output = Path(fixture).read_text(encoding="utf-8") if fixture else read_bench_output()
        result = parse_and_score(output)
    except subprocess.TimeoutExpired as exc:
        print(json.dumps({"error": "build_timeout", "detail": str(exc)})); return 1
    except subprocess.CalledProcessError as exc:
        print(json.dumps({"error": "build_failed", "returncode": exc.returncode})); return 1
    except Exception as exc:
        print(json.dumps({"error": "verification_failed", "detail": str(exc)})); return 1
    print(json.dumps(result, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
