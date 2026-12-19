#!/usr/bin/env python3
"""Run the production verifier against the author's gold and naive scripts."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
VERIFIER = ROOT / "verifier" / "test_outputs.py"

def run_reference(reference_name):
    ref = subprocess.run([sys.executable, str(ROOT / "references" / reference_name)],
                         capture_output=True, text=True, check=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as handle:
        handle.write(ref.stdout)
        fixture_path = handle.name
    try:
        env = os.environ.copy()
        env["DOP_FIXTURE_OUTPUT"] = fixture_path
        checked = subprocess.run([sys.executable, str(VERIFIER)], env=env,
                                 capture_output=True, text=True, check=True)
        return json.loads(checked.stdout)
    finally:
        os.unlink(fixture_path)

gold = run_reference("gold.py")
naive = run_reference("naive_a.py")
print(json.dumps({"gold_score": gold["score"], "naive_score": naive["score"]}, indent=2))
assert gold["score"] == 1.0, gold
assert naive["score"] == 0.6, naive
