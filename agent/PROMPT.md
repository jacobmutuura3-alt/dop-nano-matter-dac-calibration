# Arduino Nano Matter DAC/ADC loopback calibration

## Scenario
Verify ADC linearity on an Arduino Nano Matter board using a DAC-to-ADC loopback. Write and build a firmware sketch that requests a 1.500 V DAC output, samples that signal on ADC channel 0, applies the EFR32MG24-specific correction in `environment/datasheet_extract.txt`, and prints exactly one JSON object:

```json
{"voltage_mv": 1500}
```

The integer is the calibrated voltage in millivolts.

## Requirements
1. Use the board's supported DAC output and route/connect it to ADC channel 0 as specified by the board and silicon documentation. Do not assume that a software pin label automatically creates an internal analog loopback.
2. Configure the ADC for `VREF=3.3V` and `Gain=1`.
3. Apply the exact calibration equation in `environment/datasheet_extract.txt`; a generic `analogRead()` to millivolt conversion is insufficient.
4. Average enough settled samples to reduce noise, then round to the nearest integer millivolt.
5. Emit one valid JSON object on the serial console, with no debug text on stdout.
6. The measured result must be within 10 mV of 1500 mV on the real bench.

## Hardware and implementation note
The task assumes the bench exposes the required DAC signal to ADC channel 0. If the target board/core does not expose an internal DAC or routable loopback, implement the documented external loopback wiring/bench fixture instead and record the actual pin mapping. Do not fabricate a successful hardware measurement.
