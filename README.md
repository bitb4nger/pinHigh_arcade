# PinHigh Arcade

A handheld arcade for the Raspberry Pi Pico 2, written in MicroPython. It
has a menu launcher and seven games, a 240×240 ST7789 display, a one-wire
analog keypad, sound, and saved high scores.

Write-up on the blog: [pinhigh.dev](https://pinhigh.dev)

## Games

| Game | File |
|---|---|
| Snake | `snake.py` |
| Tetris | `tetris.py` |
| Flappy | `flappy.py` |
| Seaquest | `seaquest.py` |
| Space Shooter | `space_shooter.py` |
| Breakout | `breakout.py` |
| Asteroids | `asteroids.py` |

## Hardware

- Raspberry Pi Pico 2
- 240×240 ST7789 SPI display: SCK GP2, MOSI GP3, CS GP1, DC GP5, RST GP4, backlight GP0
- Keyes AD Key analog keypad: A → GP26 (VCC 3.3 V, GND)
- A piezo or speaker for `sfx.py`

## Files

| File | What it does |
|---|---|
| `main.py` | the launcher menu; add a line to `GAMES` to register a new game |
| `keys.py` | AD Key driver (reads GP26 and maps voltage ranges to buttons) |
| `rawkey.py` | prints raw ADC readings, for recalibrating `keys.py` |
| `scores.py` | saves and loads high scores |
| `sfx.py` | sound effects |
| `st7789py.py`, `vga2_8x16.py` | display driver and font |

## Installing

Flash MicroPython onto the Pico 2, then copy every `.py` file to the board
(with Thonny or `mpremote cp *.py :`). `main.py` runs on boot.

Controls: up and down to scroll the menu, ACTION to launch. In a game, press
UP on the start or game-over screen to go back to the menu.
