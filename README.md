# DOP Nano Matter DAC Calibration

This package defines a solver task: the MODEL writes the Arduino Nano Matter
firmware sketch. The author supplies the expected-output reference (`gold.py`),
a deliberately incorrect reference (`naive_a.py`), and a verifier that builds,
flashes, and grades the model's sketch on the real bench. A firmware `.ino` is
therefore intentionally not included in the author package.

## Offline scoring check

The verifier's JSON parsing and scoring path can be tested without the hardware
bench or toolchain by setting `DOP_FIXTURE_OUTPUT` to a text file. The included
simulator runs `gold.py` and `naive_a.py` and passes their output through the
production verifier:

```bash
python tools/simulate_verifier.py
```

Expected scores: gold = `1.0`; naive = `0.6`.

## Real bench execution

Without `DOP_FIXTURE_OUTPUT`, the verifier locates the model's sketch (standard
path `/app/sketch`, with current-directory fallback), runs
`nano-matter-build -o /tmp/build <sketch_dir>`, finds the generated HEX file,
flashes it through `/run/bench.sock`, and reads serial output from the bench
console. It uses `requests-unixsocket`, because standard Python `requests`
does not support a `unix_socket=` keyword argument.
