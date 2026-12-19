# Reference solution outline

1. Configure the DAC for a nominal 1.500 V output.
2. Route/connect the DAC output to ADC channel 0 using the board-supported loopback path.
3. Configure ADC reference to 3.3 V and gain to 1; acquire settled samples.
4. Convert the raw 12-bit ADC code using `V_mV = (raw_adc * 3300 / 4096) * 1.025 - 15`.
5. Round the final value to integer millivolts and print `{"voltage_mv": 1500}` as one JSON object.

The golden and naive scripts are serial-output fixtures for verifier separation. They do not build or flash firmware and are not evidence of a physical board measurement.
