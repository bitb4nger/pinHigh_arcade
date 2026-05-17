# snake.py — Snake for Pi Pico + ST7789 240x240 + Keyes_AD_Key
# On start/game over screen: ACTION = play, UP = return to menu

import machine
import st7789py as st7789
import vga2_8x16 as font
import time
import random
import scores
import sfx
from keys import Keys, UP, DOWN, LEFT, RIGHT, ACTION, NONE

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
GREEN   = st7789.color565( 50, 205,  50)
DKGREEN = st7789.color565( 30, 140,  30)
RED     = st7789.color565(220,  50,  50)
YELLOW  = st7789.color565(240, 200,   0)
GRAY    = st7789.color565( 60,  60,  60)
DGRAY   = st7789.color565( 30,  30,  30)

# ── Game constants ────────────────────────────────────────────────────────────
CELL        = 10
COLS        = 22
ROWS        = 20
OFFSET_X    = 10
OFFSET_Y    = 30
SPEED_INIT  = 150
SPEED_MIN   = 50
SPEED_STEP  = 5

keys = Keys()

# ── Helpers ───────────────────────────────────────────────────────────────────
def cell_rect(col, row):
    return OFFSET_X + col * CELL, OFFSET_Y + row * CELL

def draw_cell(col, row, color):
    x, y = cell_rect(col, row)
    tft.fill_rect(x + 1, y + 1, CELL - 2, CELL - 2, color)

def draw_grid():
    for c in range(COLS + 1):
        tft.vline(OFFSET_X + c * CELL, OFFSET_Y, ROWS * CELL, DGRAY)
    for r in range(ROWS + 1):
        tft.hline(OFFSET_X, OFFSET_Y + r * CELL, COLS * CELL, DGRAY)

def draw_score(score, high):
    tft.fill_rect(0, 0, 240, OFFSET_Y - 1, BLACK)
    tft.text(font, "SNAKE",                    4,  7, GREEN,  BLACK)
    tft.text(font, "S:{:03d}".format(score),  72,  7, WHITE,  BLACK)
    tft.text(font, "H:{:03d}".format(high),  152,  7, YELLOW, BLACK)

def place_apple(snake_set):
    while True:
        pos = (random.randint(0, COLS - 1), random.randint(0, ROWS - 1))
        if pos not in snake_set:
            return pos

def show_message(line1, line2=""):
    cx, cy = 120, 105
    w, h = 160, 50
    tft.fill_rect(cx - w//2, cy - h//2, w, h, BLACK)
    tft.rect(cx - w//2, cy - h//2, w, h, GRAY)
    tft.text(font, line1, cx - w//2 + (w - len(line1)*8)//2, cy - 14, WHITE,  BLACK)
    if line2:
        tft.text(font, line2, cx - w//2 + (w - len(line2)*8)//2, cy + 6, YELLOW, BLACK)

# ── Game loop ─────────────────────────────────────────────────────────────────
def game(high_score=0):
    start_col = COLS // 2
    start_row = ROWS // 2
    snake     = [(start_col - i, start_row) for i in range(3)]
    snake_set = set(snake)
    direction = (1, 0)
    next_dir  = direction
    score     = 0
    speed     = SPEED_INIT
    apple     = place_apple(snake_set)

    tft.fill(BLACK)
    draw_grid()
    draw_score(score, high_score)
    for seg in snake:
        draw_cell(seg[0], seg[1], GREEN)
    draw_cell(apple[0], apple[1], RED)

    last_tick = time.ticks_ms()

    while True:
        btn = keys.pressed()
        if btn == UP    and direction != (0,  1): next_dir = (0, -1)
        if btn == DOWN  and direction != (0, -1): next_dir = (0,  1)
        if btn == LEFT  and direction != (1,  0): next_dir = (-1, 0)
        if btn == RIGHT and direction != (-1, 0): next_dir = (1,  0)

        now = time.ticks_ms()
        if time.ticks_diff(now, last_tick) < speed:
            time.sleep_ms(10)
            continue
        last_tick = now
        direction = next_dir

        head = (snake[0][0] + direction[0], snake[0][1] + direction[1])
        if not (0 <= head[0] < COLS and 0 <= head[1] < ROWS):
            sfx.die()
            return score, high_score
        if head in snake_set:
            sfx.die()
            return score, high_score

        ate = (head == apple)
        snake.insert(0, head)
        snake_set.add(head)

        if ate:
            score += 1
            if score > high_score:
                high_score = score
            speed = max(SPEED_MIN, SPEED_INIT - score * SPEED_STEP)
            sfx.eat()
            draw_cell(head[0], head[1], GREEN)
            apple = place_apple(snake_set)
            draw_cell(apple[0], apple[1], RED)
            draw_score(score, high_score)
        else:
            tail = snake.pop()
            snake_set.discard(tail)
            draw_cell(tail[0], tail[1], BLACK)
            tx, ty = cell_rect(tail[0], tail[1])
            tft.pixel(tx,        ty,        DGRAY)
            tft.pixel(tx + CELL, ty,        DGRAY)
            tft.pixel(tx,        ty + CELL, DGRAY)
            tft.pixel(tx + CELL, ty + CELL, DGRAY)
            draw_cell(head[0], head[1], GREEN)

        draw_cell(snake[1][0], snake[1][1], DKGREEN)
        draw_cell(snake[0][0], snake[0][1], GREEN)

# ── Wait helper ───────────────────────────────────────────────────────────────
def wait_for_action_or_menu():
    while True:
        btn = keys.pressed()
        if btn == ACTION:
            sfx.menu_select()
            return
        if btn == UP:     raise SystemExit
        time.sleep_ms(50)

# ── Entry point ───────────────────────────────────────────────────────────────
high = scores.get('SNAKE')
while True:
    tft.fill(BLACK)
    tft.text(font, "  SNAKE",         70,  85, GREEN,  BLACK)
    tft.text(font, "ACTION to play",  24, 108, WHITE,  BLACK)
    tft.text(font, "UP     = menu",   24, 124, GRAY,   BLACK)
    tft.text(font, "HI:{:03d}".format(high), 84, 147, YELLOW, BLACK)

    wait_for_action_or_menu()

    score, high = game(high)
    scores.save('SNAKE', high)
    sfx.game_over()
    show_message("GAME OVER", "S:{:03d} H:{:03d}".format(score, high))
    time.sleep_ms(1000)
    tft.fill_rect(40, 128, 160, 36, BLACK)
    tft.text(font, "ACTION = retry", 28, 132, WHITE, BLACK)
    tft.text(font, "UP     = menu",  28, 148, GRAY,  BLACK)

    wait_for_action_or_menu()
