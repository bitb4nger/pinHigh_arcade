# rawkey.py — prints raw ADC value continuously, no filtering at all
# Hold each button and watch the number stabilize.

import machine
import time

adc = machine.ADC(26)

while True:
    print(adc.read_u16())
    time.sleep_ms(100)
