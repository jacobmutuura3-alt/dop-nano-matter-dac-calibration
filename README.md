# DOP Nano Matter DAC Calibration

This package contains the prompt, calibration extract, bench verifier, and reference fixtures.

## Offline fixture check
Run:
```bash
python references/gold.py
python references/naive_a.py
python tools/simulate_verifier.py
```

Expected fixture scores are 1.0 for 1500 mV and 0.6 for 1460 mV. The fixture simulator is intentionally separate from the real-hardware bench verifier.

## Real bench
The verifier runs `nano-matter-build`, flashes `/run/bench.sock`, and reads serial output. The supplied brief's `requests.post(..., unix_socket=...)` keyword is not part of the standard `requests` API; this package uses `requests-unixsocket` and the equivalent `http+unix` URL. A physical bench is required to validate build/flash/measurement behavior.
