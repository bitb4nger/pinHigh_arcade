# sfx.py — Sound effects for PinHigh Arcade
# Wiring: GP18 -> 220ohm -> speaker(+) -> speaker(-) -> GND
#
# Usage:
#   import sfx
#   sfx.shoot()
#   sfx.die()
#   sfx.score()
#   sfx.level_up()
#   sfx.menu_move()
#   sfx.menu_select()
#   sfx.bounce()
#   sfx.brick_hit()
#   sfx.rescue()
#   sfx.surface()
#   sfx.oxygen_low()

from machine import Pin, PWM
import time

_pwm = PWM(Pin(18))
_pwm.duty_u16(0)

def _tone(freq, ms):
    _pwm.freq(freq)
    _pwm.duty_u16(32768)
    time.sleep_ms(ms)
    _pwm.duty_u16(0)

def _seq(notes):
    """Play a sequence of (freq, ms) tuples with no gap."""
    for freq, ms in notes:
        if freq == 0:
            _pwm.duty_u16(0)
        else:
            _pwm.freq(freq)
            _pwm.duty_u16(32768)
        time.sleep_ms(ms)
    _pwm.duty_u16(0)

# ── Effects ───────────────────────────────────────────────────────────────────

def shoot():
    """Short rising blip — player fires."""
    _seq([(800, 25), (1200, 25)])

def eat():
    """Apple collected / item picked up."""
    _seq([(600, 40), (900, 40)])

def score():
    """Points scored — quick upward chirp."""
    _seq([(500, 30), (700, 30), (900, 40)])

def bounce():
    """Ball or object bounces — soft tick."""
    _tone(300, 20)

def brick_hit():
    """Brick destroyed."""
    _seq([(800, 20), (400, 20)])

def die():
    """Player death — descending sad tones."""
    _seq([(440, 80), (330, 80), (220, 80), (150, 150)])

def level_up():
    """Level or wave complete — ascending fanfare."""
    _seq([(392, 80), (523, 80), (659, 80), (784, 160)])

def rescue():
    """Diver rescued in Seaquest."""
    _seq([(600, 50), (800, 50), (1000, 80)])

def surface():
    """Sub surfaces in Seaquest."""
    _seq([(300, 60), (400, 60), (500, 60)])

def oxygen_low():
    """Urgent warning beep — oxygen critical."""
    _seq([(880, 40), (0, 40), (880, 40)])

def explosion():
    """Enemy explosion — low rumble."""
    _seq([(150, 30), (120, 30), (90, 40)])

def menu_move():
    """Menu cursor movement — soft tick."""
    _tone(440, 20)

def menu_select():
    """Menu item selected."""
    _seq([(523, 50), (659, 80)])

def game_over():
    """Game over fanfare."""
    _seq([(392, 100), (330, 100), (294, 100), (220, 300)])
