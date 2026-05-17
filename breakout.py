# breakout.py — Breakout / Arkanoid clone
# Pi Pico 2 + ST7789 240x240 + Keyes_AD_Key
#
# Controls:
#   LEFT/RIGHT = move paddle
#   ACTION     = launch ball (when stuck on paddle)
#
# On start/game over:
#   ACTION = play/retry  |  UP = menu

import machine
import st7789py as st7789
import vga2_8x16 as font
import time
import random
import scores
import sfx
from keys import Keys, UP, DOWN, LEFT, RIGHT, ACTION, NONE

# ── Display ───────────────────────────────────────────────────────────────────
spi = machine.SPI(0, baudrate=20_000_000, polarity=0, phase=0,
    sck=machine.Pin(2), mosi=machine.Pin(3))
tft = st7789.ST7789(spi, 240, 240,
    reset=machine.Pin(4, machine.Pin.OUT),
    dc=machine.Pin(5, machine.Pin.OUT),
    cs=machine.Pin(1, machine.Pin.OUT),
    backlight=machine.Pin(0, machine.Pin.OUT),
    rotation=0, color_order=st7789.RGB)
tft.inversion_mode(True)

# ── Colors ────────────────────────────────────────────────────────────────────
BLACK   = st7789.BLACK
WHITE   = st7789.WHITE
GRAY    = st7789.color565( 60,  60,  60)
DGRAY   = st7789.color565( 25,  25,  25)
CYAN    = st7789.color565(  0, 220, 220)
GREEN   = st7789.color565( 50, 190,  50)
YELLOW  = st7789.color565(220, 210,   0)
RED     = st7789.color565(210,  45,  45)
ORANGE  = st7789.color565(230, 115,   0)
BLUE    = st7789.color565( 40,  90, 220)
PURPLE  = st7789.color565(160,  50, 210)
PADDLE_C= st7789.color565(180, 180, 180)
BALL_C  = st7789.color565(255, 255, 255)

# Brick colors by row (top to bottom): purple→red→orange→yellow→green→cyan
BRICK_COLORS = [PURPLE, RED, ORANGE, YELLOW, GREEN, CYAN]
BRICK_PTS    = [60, 50, 40, 30, 20, 10]

# ── Layout ────────────────────────────────────────────────────────────────────
W         = 240
H         = 240
HUD_H     = 20
WALL_LEFT = 2
WALL_RIGHT= W - 2

BRICK_COLS  = 10
BRICK_ROWS  = 6
BRICK_W     = 21
BRICK_H     = 9
BRICK_GAP   = 2
BRICK_X_OFF = 5    # left edge of first brick
BRICK_Y_OFF = HUD_H + 10   # top edge of first brick row

PADDLE_W  = 44
PADDLE_H  = 6
PADDLE_Y  = H - 20
PADDLE_X0 = W // 2 - PADDLE_W // 2   # start position

BALL_W    = 5
BALL_H    = 5
BALL_Y0   = PADDLE_Y - BALL_H - 1    # resting on paddle

PADDLE_SPD = 4

# ── Helpers ───────────────────────────────────────────────────────────────────
def brick_rect(col, row):
    """Return (x, y) top-left of a brick."""
    x = BRICK_X_OFF + col * (BRICK_W + BRICK_GAP)
    y = BRICK_Y_OFF + row * (BRICK_H + BRICK_GAP)
    return x, y

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def overlaps(ax, ay, aw, ah, bx, by, bw, bh):
    return ax < bx+bw and ax+aw > bx and ay < by+bh and ay+ah > by

# ── Draw helpers ──────────────────────────────────────────────────────────────
def draw_paddle(x, col=PADDLE_C):
    tft.fill_rect(x, PADDLE_Y, PADDLE_W, PADDLE_H, col)
    if col != BLACK:
        tft.hline(x, PADDLE_Y, PADDLE_W, WHITE)   # highlight top edge

def draw_ball(x, y, col=BALL_C):
    tft.fill_rect(int(x), int(y), BALL_W, BALL_H, col)

def draw_brick(col, row, bricks):
    if not bricks[row][col]:
        return
    bx, by = brick_rect(col, row)
    c = BRICK_COLORS[row]
    tft.fill_rect(bx,   by,   BRICK_W, BRICK_H, c)
    tft.hline(bx, by, BRICK_W, WHITE)     # top highlight
    tft.vline(bx, by, BRICK_H, WHITE)     # left highlight
    tft.hline(bx, by + BRICK_H - 1, BRICK_W, DGRAY)  # bottom shadow

def erase_brick(col, row):
    bx, by = brick_rect(col, row)
    tft.fill_rect(bx, by, BRICK_W, BRICK_H, BLACK)

def draw_all_bricks(bricks):
    for r in range(BRICK_ROWS):
        for c in range(BRICK_COLS):
            if bricks[r][c]:
                draw_brick(c, r, bricks)

def draw_walls():
    tft.vline(WALL_LEFT - 1, HUD_H, H - HUD_H, GRAY)
    tft.vline(WALL_RIGHT,    HUD_H, H - HUD_H, GRAY)

def draw_hud(score, hi, level, lives):
    tft.fill_rect(0, 0, W, HUD_H, BLACK)
    tft.text(font, "S:{:05d}".format(score), 2,  2, WHITE,  BLACK)
    tft.text(font, "L:{:02d}".format(level), 104, 2, CYAN,   BLACK)
    tft.text(font, "V:{}".format(lives),     152, 2, GREEN,  BLACK)
    tft.text(font, "H:{:05d}".format(hi),    178, 2, GRAY,   BLACK)
    tft.hline(0, HUD_H - 1, W, DGRAY)

def new_bricks():
    return [[True] * BRICK_COLS for _ in range(BRICK_ROWS)]

def bricks_remaining(bricks):
    return sum(bricks[r][c] for r in range(BRICK_ROWS) for c in range(BRICK_COLS))

# ── Ball speed ────────────────────────────────────────────────────────────────
def level_speed(level):
    return 2.2 + level * 0.3

# ── Main game ─────────────────────────────────────────────────────────────────
def game(high_score=0):
    score  = 0
    level  = 1
    lives  = 3
    bricks = new_bricks()

    paddle_x = PADDLE_X0

    # Ball state: position, velocity, and whether it's stuck on paddle
    ball_x  = float(paddle_x + PADDLE_W // 2 - BALL_W // 2)
    ball_y  = float(BALL_Y0)
    spd     = level_speed(level)
    ball_dx = spd * 0.6
    ball_dy = -spd
    stuck   = True    # ball rests on paddle until ACTION pressed

    tft.fill(BLACK)
    draw_walls()
    draw_all_bricks(bricks)
    draw_paddle(paddle_x)
    draw_ball(ball_x, ball_y)
    draw_hud(score, high_score, level, lives)

    last_tick = time.ticks_ms()
    hud_dirty = False

    while True:
        now = time.ticks_ms()
        if time.ticks_diff(now, last_tick) < 30:
            time.sleep_ms(5)
            continue
        last_tick = now

        held = keys.read()
        btn  = keys.pressed()

        # ── Move paddle ───────────────────────────────────────────────────
        old_px = paddle_x
        if held == LEFT:
            paddle_x = max(WALL_LEFT, paddle_x - PADDLE_SPD * 2)
        elif held == RIGHT:
            paddle_x = min(WALL_RIGHT - PADDLE_W, paddle_x + PADDLE_SPD * 2)

        if paddle_x != old_px:
            draw_paddle(old_px, BLACK)
            if stuck:
                # Move ball with paddle
                draw_ball(ball_x, ball_y, BLACK)
                ball_x = float(paddle_x + PADDLE_W // 2 - BALL_W // 2)
                ball_y = float(BALL_Y0)
            draw_paddle(paddle_x)
            if stuck:
                draw_ball(ball_x, ball_y)

        # ── Launch ────────────────────────────────────────────────────────
        if stuck and btn == ACTION:
            stuck   = False
            spd     = level_speed(level)
            ball_dx = spd * (random.uniform(-0.5, 0.5))
            ball_dy = -spd
            sfx.shoot()

        # ── Move ball ─────────────────────────────────────────────────────
        if not stuck:
            draw_ball(ball_x, ball_y, BLACK)

            old_bx = ball_x
            old_by = ball_y
            ball_x += ball_dx
            ball_y += ball_dy

            # Wall collisions
            if ball_x <= WALL_LEFT:
                ball_x = float(WALL_LEFT)
                ball_dx = abs(ball_dx)
                sfx.bounce()
            elif ball_x + BALL_W >= WALL_RIGHT:
                ball_x = float(WALL_RIGHT - BALL_W)
                ball_dx = -abs(ball_dx)
                sfx.bounce()

            # Ceiling collision
            if ball_y <= HUD_H:
                ball_y = float(HUD_H)
                ball_dy = abs(ball_dy)
                sfx.bounce()

            # Paddle collision
            if (ball_y + BALL_H >= PADDLE_Y and
                ball_y + BALL_H <= PADDLE_Y + PADDLE_H + abs(ball_dy) and
                ball_x + BALL_W > paddle_x and
                ball_x < paddle_x + PADDLE_W):
                ball_y  = float(PADDLE_Y - BALL_H)
                ball_dy = -abs(ball_dy)
                # Angle based on offset from paddle center
                offset  = (ball_x + BALL_W / 2) - (paddle_x + PADDLE_W / 2)
                ball_dx = offset / 6.0
                # Maintain speed
                cur_spd = level_speed(level)
                ball_dx = clamp(ball_dx, -cur_spd * 0.9, cur_spd * 0.9)
                sfx.bounce()

            # Brick collision
            bx_i = int(ball_x)
            by_i = int(ball_y)
            hit_brick = False
            for r in range(BRICK_ROWS):
                if hit_brick: break
                for c in range(BRICK_COLS):
                    if not bricks[r][c]: continue
                    brx, bry = brick_rect(c, r)
                    if overlaps(bx_i, by_i, BALL_W, BALL_H, brx, bry, BRICK_W, BRICK_H):
                        bricks[r][c] = False
                        erase_brick(c, r)
                        score += BRICK_PTS[r] * level
                        if score > high_score:
                            high_score = score
                        hud_dirty = True
                        sfx.brick_hit()
                        # Determine reflection direction
                        was_above = old_by + BALL_H <= bry + 2
                        was_below = old_by >= bry + BRICK_H - 2
                        if was_above or was_below:
                            ball_dy = -ball_dy
                        else:
                            ball_dx = -ball_dx
                        hit_brick = True
                        break

            # Ball lost
            if ball_y > H + 10:
                sfx.die()
                lives -= 1
                hud_dirty = True
                if lives <= 0:
                    return score, high_score
                # Reset ball to paddle
                stuck  = True
                ball_x = float(paddle_x + PADDLE_W // 2 - BALL_W // 2)
                ball_y = float(BALL_Y0)
                draw_ball(ball_x, ball_y)
            else:
                draw_ball(ball_x, ball_y)

            # Level clear
            if bricks_remaining(bricks) == 0:
                sfx.level_up()
                level += 1
                hud_dirty = True
                tft.fill_rect(60, 108, 120, 24, BLACK)
                tft.text(font, "LEVEL {:02d}!".format(level), 64, 112, CYAN, BLACK)
                time.sleep_ms(900)
                tft.fill_rect(60, 108, 120, 24, BLACK)
                bricks   = new_bricks()
                stuck    = True
                ball_x   = float(paddle_x + PADDLE_W // 2 - BALL_W // 2)
                ball_y   = float(BALL_Y0)
                draw_all_bricks(bricks)
                draw_ball(ball_x, ball_y)

        draw_paddle(paddle_x)

        if hud_dirty:
            draw_hud(score, high_score, level, lives)
            draw_walls()
            hud_dirty = False

    return score, high_score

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
keys = Keys()
high = scores.get('BREAKOUT')
while True:
    tft.fill(BLACK)
    tft.text(font, " BREAKOUT",       48,  65, CYAN,   BLACK)
    tft.text(font, "L/R = paddle",    24,  93, WHITE,  BLACK)
    tft.text(font, "ACTION = launch", 24, 109, WHITE,  BLACK)
    tft.text(font, "Clear all bricks",24, 125, GRAY,   BLACK)
    tft.text(font, "3 lives",         24, 141, GRAY,   BLACK)
    # Draw a mini brick preview
    for ri, rc in enumerate(BRICK_COLORS):
        tft.fill_rect(158, 93 + ri * 11, 50, 9, rc)
    tft.text(font, "ACTION to play",  24, 172, WHITE,  BLACK)
    tft.text(font, "UP     = menu",   24, 188, GRAY,   BLACK)
    tft.text(font, "HI:{:05d}".format(high), 56, 210, YELLOW, BLACK)

    wait_for_action_or_menu()

    score, high = game(high)
    scores.save('BREAKOUT', high)
    sfx.game_over()

    tft.fill_rect(28, 95, 184, 50, BLACK)
    tft.rect(28, 95, 184, 50, GRAY)
    tft.text(font, "  GAME OVER",                        36, 103, RED,    BLACK)
    tft.text(font, "S:{:05d} H:{:05d}".format(score, high), 36, 121, YELLOW, BLACK)
    time.sleep_ms(1200)

    tft.fill_rect(20, 158, 200, 36, BLACK)
    tft.text(font, "ACTION = retry", 28, 162, WHITE, BLACK)
    tft.text(font, "UP     = menu",  28, 178, GRAY,  BLACK)

    wait_for_action_or_menu()
