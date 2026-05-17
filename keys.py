# keys.py — Keyes_AD_Key driver for Pi Pico
# Calibrated values:
#   LEFT   ~0-500   (< 1000)
#   UP     ~9000    (6000  – 12000)
#   DOWN   ~21000   (17000 – 26000)
#   RIGHT  ~32000   (28000 – 37000)
#   ACTION ~47000   (43000 – 52000)
#   NONE   ~65535   (> 60000)
#
# Wiring:
#   VCC -> 3.3V  |  GND -> GND  |  A -> GP26

import machine

NONE   = 0
RIGHT  = 1
UP     = 2
DOWN   = 3
LEFT   = 4
ACTION = 5

class Keys:
    def __init__(self, pin=26):
        self.adc = machine.ADC(pin)
        self._last = NONE

    def read(self):
        """Return the currently pressed button constant, or NONE."""
        v = self.adc.read_u16()
        if v < 1000:
            return LEFT
        elif 6000 < v < 12000:
            return UP
        elif 17000 < v < 26000:
            return DOWN
        elif 28000 < v < 37000:
            return RIGHT
        elif 43000 < v < 52000:
            return ACTION
        else:
            return NONE

    def pressed(self):
        """Return button only on the initial press — ignores held buttons.
        Call this in your game loop for single-step movement."""
        current = self.read()
        if current != NONE and current != self._last:
            self._last = current
            return current
        if current == NONE:
            self._last = NONE
        return NONE
