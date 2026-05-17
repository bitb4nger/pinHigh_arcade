# flappy.py — Flappy Bird for Pi Pico + ST7789 240x240 + Keyes_AD_Key
# On start/game over screen: ACTION = play, UP = return to menu

import machine
import st7789py as st7789
import vga2_8x16 as font
import time
import random
import scores
from keys import Keys, UP, ACTION, NONE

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
YELLOW  = st7789.color565(240, 210,   0)
GREEN   = st7789.color565( 50, 180,  50)
DKGREEN = st7789.color565( 30, 120,  30)
SKY     = st7789.color565(100, 180, 240)
GROUND  = st7789.color565(180, 130,  70)
DKGND   = st7789.color565(120,  85,  40)
RED     = st7789.color565(220,  50,  50)
GRAY    = st7789.color565( 60,  60,  60)
ORANGE  = st7789.color565(240, 140,   0)

W        = 240
H        = 240
SCORE_H  = 20
GROUND_Y = H - 20
PLAY_H   = GROUND_Y - SCORE_H

BIRD_X   = 40
BIRD_W   = 16
BIRD_H   = 12
FLAP_VEL = -4.5
GRAVITY  = 0.45

PIPE_W          = 22
PIPE_GAP_INIT   = 68
PIPE_GAP_MIN    = 44
PIPE_GAP_STEP   = 2
PIPE_SPEED_INIT = 2.5
PIPE_SPEED_MAX  = 5.0
PIPE_SPEED_STEP = 0.2
PIPE_SPACING    = 110
NUM_PIPES       = 3
TICK_MS         = 30

keys = Keys()

# ── Helpers ───────────────────────────────────────────────────────────────────
def draw_score_bar(score, high):
    tft.fill_rect(0, 0, W, SCORE_H, BLACK)
    tft.text(font, "S:{:03d}".format(score),  4,  2, WHITE,  BLACK)
    tft.text(font, "H:{:03d}".format(high),  140,  2, YELLOW, BLACK)

def draw_ground():
    tft.fill_rect(0, GROUND_Y, W, H - GROUND_Y, GROUND)
    tft.hline(0, GROUND_Y, W, DKGND)

def draw_pipe(x, gap_top, gap_bot):
    if gap_top > SCORE_H:
        tft.fill_rect(x, SCORE_H, PIPE_W, gap_top - SCORE_H, GREEN)
        tft.fill_rect(x - 2, gap_top - 6, PIPE_W + 4, 6, DKGREEN)
    if gap_bot < GROUND_Y:
        tft.fill_rect(x, gap_bot + 6, PIPE_W, GROUND_Y - gap_bot - 6, GREEN)
        tft.fill_rect(x - 2, gap_bot, PIPE_W + 4, 6, DKGREEN)

def draw_bird(y):
    by = int(y)
    tft.fill_rect(BIRD_X,      by,     BIRD_W, BIRD_H, YELLOW)
    tft.fill_rect(BIRD_X + 10, by + 2, 4,      4,      ORANGE)
    tft.pixel(BIRD_X + 12, by + 1, WHITE)

def pipe_gap(score):
    return max(PIPE_GAP_MIN, PIPE_GAP_INIT - (score // 10) * PIPE_GAP_STEP)

def pipe_speed(score):
    return min(PIPE_SPEED_MAX, PIPE_SPEED_INIT + (score // 10) * PIPE_SPEED_STEP)

def bird_collides(bird_y, pipe_x, gap_top, gap_bot):
    bx1 = BIRD_X + 2;  bx2 = BIRD_X + BIRD_W - 2
    by1 = int(bird_y) + 1;  by2 = int(bird_y) + BIRD_H - 1
    if bx2 < pipe_x - 2 or bx1 > pipe_x + PIPE_W + 2: return False
    return by1 < gap_top or by2 > gap_bot

def draw_bg():
    tft.fill_rect(0, SCORE_H, W, GROUND_Y - SCORE_H, SKY)
    draw_ground()

# ── Wait helper ───────────────────────────────────────────────────────────────
def wait_for_action_or_menu():
    while True:
        btn = keys.pressed()
        if btn == ACTION: return
        if btn == UP:     raise SystemExit
        time.sleep_ms(50)

# ── Main game ─────────────────────────────────────────────────────────────────
def game(high_score=0):
    draw_bg()
    draw_score_bar(0, high_score)

    bird_y   = float(SCORE_H + PLAY_H // 2 - BIRD_H // 2)
    bird_vel = 0.0
    gap      = pipe_gap(0)
    speed    = pipe_speed(0)

    pipes = []
    for i in range(NUM_PIPES):
        px     = W + i * PIPE_SPACING
        center = random.randint(SCORE_H + gap // 2 + 10, GROUND_Y - gap // 2 - 10)
        pipes.append([float(px), center - gap // 2, center + gap // 2, False])

    score      = 0
    last_score = -1
    last_tick  = time.ticks_ms()

    while True:
        now = time.ticks_ms()
        if time.ticks_diff(now, last_tick) < TICK_MS:
            time.sleep_ms(5)
            continue
        last_tick = now

        if keys.pressed() == ACTION:
            bird_vel = FLAP_VEL

        bird_vel += GRAVITY
        bird_y   += bird_vel

        if score != last_score:
            speed      = pipe_speed(score)
            gap        = pipe_gap(score)
            last_score = score

        tft.fill_rect(0, SCORE_H, W, GROUND_Y - SCORE_H, SKY)

        for p in pipes:
            p[0] -= speed
            if p[0] < -PIPE_W - 4:
                p[0] = max(q[0] for q in pipes) + PIPE_SPACING
                center = random.randint(SCORE_H + gap // 2 + 10, GROUND_Y - gap // 2 - 10)
                p[1] = center - gap // 2
                p[2] = center + gap // 2
                p[3] = False
            draw_pipe(int(p[0]), p[1], p[2])
            if not p[3] and p[0] + PIPE_W < BIRD_X:
                p[3]  = True
                score += 1
                if score > high_score:
                    high_score = score
                draw_score_bar(score, high_score)

        draw_ground()
        draw_bird(bird_y)

        if bird_y + BIRD_H >= GROUND_Y or bird_y < SCORE_H:
            return score, high_score
        for p in pipes:
            if bird_collides(bird_y, int(p[0]), p[1], p[2]):
                return score, high_score

# ── Entry point ───────────────────────────────────────────────────────────────
high = scores.get('FLAPPY')
while True:
    tft.fill(BLACK)
    tft.text(font, " FLAPPY",        60,  80, YELLOW, BLACK)
    tft.text(font, "ACTION to play", 24, 103, WHITE,  BLACK)
    tft.text(font, "UP     = menu",  24, 119, GRAY,   BLACK)
    tft.text(font, "HI:{:03d}".format(high), 84, 142, ORANGE, BLACK)

    wait_for_action_or_menu()

    score, high = game(high)
    scores.save('FLAPPY', high)

    cx, cy = W // 2, H // 2
    tft.fill_rect(cx - 76, cy - 32, 152, 64, BLACK)
    tft.rect(cx - 76, cy - 32, 152, 64, GRAY)
    tft.text(font, "GAME OVER",                              cx - 72, cy - 24, RED,    BLACK)
    tft.text(font, "S:{:03d} H:{:03d}".format(score, high), cx - 72, cy -  6, YELLOW, BLACK)
    tft.text(font, "ACTION = retry",                         cx - 72, cy + 12, WHITE,  BLACK)
    tft.text(font, "UP     = menu",                          cx - 72, cy + 28, GRAY,   BLACK)
    time.sleep_ms(1000)

    wait_for_action_or_menu()
