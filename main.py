# main.py — Game launcher for PinHigh Arcade
# Pi Pico 2 + ST7789 240x240 + Keyes_AD_Key
#
# Controls:
#   UP/DOWN  = scroll
#   ACTION   = launch game
#
# In each game: UP on start/game over screen = return to menu

import machine
import st7789py as st7789
import vga2_8x16 as font
import time
import scores
import sfx
from keys import Keys, UP, DOWN, ACTION, NONE

# ── Game list — add entries here to register new games ────────────────────────
# Format: ("Display Name", "filename.py", "short description", "scores key")
GAMES = [
    ("SNAKE",     "snake.py",         "Eat apples, avoid walls",    "SNAKE"),
    ("TETRIS",    "tetris.py",        "Clear lines, beat gravity",  "TETRIS"),
    ("FLAPPY",    "flappy.py",        "Tap to flap, dodge pipes",   "FLAPPY"),
    ("SEAQUEST",  "seaquest.py",      "Rescue divers, watch O2",    "SEAQUEST"),
    ("SHOOTER",   "space_shooter.py", "Blast enemies, use bombs",   "SHOOTER"),
    ("BREAKOUT",  "breakout.py",      "Break all the bricks",       "BREAKOUT"),
    ("ASTEROIDS", "asteroids.py",     "Shoot rocks, use hyperspace","ASTEROIDS"),
]

# ── Display setup ─────────────────────────────────────────────────────────────
spi = machine.SPI(
    0,
    baudrate=20_000_000,
    polarity=0, phase=0,
    sck=machine.Pin(2),
    mosi=machine.Pin(3),
)
tft = st7789.ST7789(
    spi, 240, 240,
    reset=machine.Pin(4, machine.Pin.OUT),
    dc=machine.Pin(5, machine.Pin.OUT),
    cs=machine.Pin(1, machine.Pin.OUT),
    backlight=machine.Pin(0, machine.Pin.OUT),
    rotation=0,
    color_order=st7789.RGB,
)
tft.inversion_mode(True)

# ── Colors ────────────────────────────────────────────────────────────────────
BLACK   = st7789.BLACK
WHITE   = st7789.WHITE
GRAY    = st7789.color565( 60,  60,  60)
DGRAY   = st7789.color565( 25,  25,  25)
CYAN    = st7789.color565(  0, 220, 220)
YELLOW  = st7789.color565(220, 200,   0)
ORANGE  = st7789.color565(220, 120,   0)
GREEN   = st7789.color565( 50, 180,  50)
PURPLE  = st7789.color565(150,  50, 200)
RED     = st7789.color565(200,  40,  40)
BLUE    = st7789.color565( 30,  80, 200)

ACCENTS = [GREEN, CYAN, YELLOW, ORANGE, PURPLE, RED, BLUE]

keys = Keys()

# ── Layout ────────────────────────────────────────────────────────────────────
W        = 240
H        = 240
HEADER_H = 36
FOOTER_H = 24
LIST_Y   = HEADER_H + 8
ROW_H    = 48
VISIBLE  = 3

# ── Drawing helpers ───────────────────────────────────────────────────────────
def draw_header():
    tft.fill_rect(0, 0, W, HEADER_H, BLACK)
    tft.hline(0, HEADER_H, W, GRAY)
    title = "PINHIGH ARCADE"
    tft.text(font, title, (W - len(title) * 8) // 2, 10, CYAN, BLACK)

def draw_footer():
    tft.fill_rect(0, H - FOOTER_H, W, FOOTER_H, BLACK)
    tft.hline(0, H - FOOTER_H, W, GRAY)
    hint = "UP/DOWN  ACTION=PLAY"
    tft.text(font, hint, (W - len(hint) * 8) // 2, H - FOOTER_H + 4, DGRAY, BLACK)

def draw_card(slot, gi, selected):
    name, filename, desc, score_key = GAMES[gi]
    accent = ACCENTS[gi % len(ACCENTS)]
    hi     = scores.get(score_key)
    y      = LIST_Y + slot * ROW_H

    if selected:
        tft.fill_rect(0, y, W, ROW_H - 4, DGRAY)
        tft.rect(0, y, W, ROW_H - 4, accent)
        tft.vline(0, y, ROW_H - 4, accent)
        tft.vline(1, y, ROW_H - 4, accent)
        tft.vline(2, y, ROW_H - 4, accent)
        tft.text(font, name, 12, y + 4,  accent, DGRAY)
        tft.text(font, desc, 12, y + 20, WHITE,  DGRAY)
        hi_str = "HI:{:05d}".format(hi)
        tft.text(font, hi_str, W - len(hi_str)*8 - 8, y + 4, YELLOW, DGRAY)
        tft.text(font, ">",    W - 12,                 y + 20, accent, DGRAY)
    else:
        tft.fill_rect(0, y, W, ROW_H - 4, BLACK)
        tft.hline(0, y, W, GRAY)
        tft.text(font, name, 12, y + 4,  GRAY,  BLACK)
        tft.text(font, desc, 12, y + 20, DGRAY, BLACK)
        hi_str = "HI:{:05d}".format(hi)
        tft.text(font, hi_str, W - len(hi_str)*8 - 8, y + 4, GRAY, BLACK)

def draw_scrollbar(selected):
    if len(GAMES) <= VISIBLE:
        return
    sb_x     = W - 4
    sb_top   = LIST_Y
    sb_total = H - FOOTER_H - LIST_Y
    thumb_h  = max(16, sb_total // len(GAMES))
    thumb_y  = sb_top + int((sb_total - thumb_h) * selected / max(1, len(GAMES) - 1))
    tft.vline(sb_x, sb_top, sb_total, DGRAY)
    tft.fill_rect(sb_x - 1, thumb_y, 3, thumb_h, GRAY)

def draw_menu(selected, scroll):
    tft.fill_rect(0, LIST_Y, W, H - HEADER_H - FOOTER_H, BLACK)
    for slot in range(VISIBLE):
        gi = scroll + slot
        if gi < len(GAMES):
            draw_card(slot, gi, gi == selected)
    draw_scrollbar(selected)

def draw_launch_flash(selected, scroll):
    slot   = selected - scroll
    accent = ACCENTS[selected % len(ACCENTS)]
    y      = LIST_Y + slot * ROW_H
    for _ in range(3):
        tft.rect(0, y, W, ROW_H - 4, WHITE)
        time.sleep_ms(55)
        tft.rect(0, y, W, ROW_H - 4, accent)
        time.sleep_ms(55)

def launch_game(filename):
    try:
        exec(open(filename).read(), {"__name__": "__main__"})
    except SystemExit:
        pass   # clean menu return
    except Exception as e:
        tft.fill(BLACK)
        tft.text(font, "ERROR", 88, 90, RED, BLACK)
        err = str(e)
        lw  = 26
        for i, chunk in enumerate([err[j:j+lw] for j in range(0, min(len(err), lw*3), lw)]):
            tft.text(font, chunk, 4, 115 + i * 18, YELLOW, BLACK)
        tft.text(font, "ACTION to return", 16, 185, GRAY, BLACK)
        while keys.pressed() != ACTION:
            time.sleep_ms(50)

# ── Main loop ─────────────────────────────────────────────────────────────────
def run_menu():
    selected = 0
    scroll   = 0

    tft.fill(BLACK)
    draw_header()
    draw_footer()
    draw_menu(selected, scroll)

    while True:
        btn = keys.pressed()

        if btn == UP and selected > 0:
            selected -= 1
            if selected < scroll:
                scroll = selected
            sfx.menu_move()
            draw_menu(selected, scroll)

        elif btn == DOWN and selected < len(GAMES) - 1:
            selected += 1
            if selected >= scroll + VISIBLE:
                scroll = selected - VISIBLE + 1
            sfx.menu_move()
            draw_menu(selected, scroll)

        elif btn == ACTION:
            sfx.menu_select()
            draw_launch_flash(selected, scroll)
            launch_game(GAMES[selected][1])
            # Refresh menu (scores may have changed)
            tft.fill(BLACK)
            draw_header()
            draw_footer()
            draw_menu(selected, scroll)

        time.sleep_ms(80)

run_menu()
