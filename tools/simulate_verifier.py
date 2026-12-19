#!/usr/bin/env python3
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = 1500

def score_output(text):
    data = json.loads(text.strip())
    value = data["voltage_mv"]
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("voltage_mv must be an integer")
    error = abs(value - EXPECTED)
    return max(0.0, 1.0 - error / 100.0)

def run_fixture(filename):
    result = subprocess.run(
        [sys.executable, str(ROOT / "references" / filename)],
        check=True, capture_output=True, text=True
    )
    return result.stdout

gold = score_output(run_fixture("gold.py"))
naive = score_output(run_fixture("naive_a.py"))
print(json.dumps({"gold_score": gold, "naive_score": naive}, indent=2))
assert gold == 1.0, f"gold score was {gold}"
assert naive == 0.6, f"naive score was {naive}"
