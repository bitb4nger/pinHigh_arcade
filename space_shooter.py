# space_shooter.py — Vertical space shooter
# Pi Pico 2 + ST7789 240x240 + Keyes_AD_Key
#
# Controls:
#   LEFT/RIGHT = move ship
#   ACTION     = fire (max 3 bullets, 250ms cooldown)
#   UP         = bomb — clears screen (1 per wave)
#
# On start/game over:
#   ACTION = play/retry  |  UP = menu

import machine
import st7789py as st7789
import vga2_8x16 as font
import time
import random
import scores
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
DGRAY   = st7789.color565( 20,  20,  20)
CYAN    = st7789.color565(  0, 220, 220)
GREEN   = st7789.color565( 50, 200,  50)
YELLOW  = st7789.color565(220, 210,   0)
RED     = st7789.color565(210,  40,  40)
ORANGE  = st7789.color565(230, 120,   0)
PURPLE  = st7789.color565(160,  50, 210)
PINK    = st7789.color565(220,  80, 180)
BLUE    = st7789.color565( 30,  80, 210)
DKCYAN  = st7789.color565(  0, 130, 130)
STAR_C  = st7789.color565( 80,  80,  80)

ENEMY_COLS = [GREEN, YELLOW, RED]   # color per enemy type

# ── Layout ────────────────────────────────────────────────────────────────────
W        = 240
H        = 240
HUD_H    = 26
PLAY_TOP = HUD_H
PLAY_BOT = H - 1

SHIP_W   = 16;  SHIP_H  = 10
ENE_W    = 12;  ENE_H   = 8
BULL_W   = 2;   BULL_H  = 6
EBULL_W  = 2;   EBULL_H = 4
EXP_W    = 10;  EXP_H   = 8
SHIP_Y   = H - SHIP_H - 12   # fixed ship row

# ── Config ────────────────────────────────────────────────────────────────────
SHIP_SPD  = 3
BULL_SPD  = 8
EBULL_SPD = 3
SHOT_CD   = 250    # ms
MAX_BULLS = 3
ENE_KILLS = 10     # kills per wave
ENE_SCORE = [10, 20, 30]   # per type
TICK_MS   = 35

keys = Keys()

# ── Sprites ───────────────────────────────────────────────────────────────────
def draw_ship(x, col=CYAN):
    y = SHIP_Y
    tft.fill_rect(x+7,  y,   2,  2, col)
    tft.fill_rect(x+5,  y+2, 6,  2, col)
    tft.fill_rect(x+2,  y+4, 12, 2, col)
    tft.fill_rect(x,    y+6, 16, 2, col)
    tft.fill_rect(x+5,  y+8, 2,  2, ORANGE)
    tft.fill_rect(x+9,  y+8, 2,  2, ORANGE)

def erase_ship(x):
    tft.fill_rect(x, SHIP_Y, SHIP_W, SHIP_H, BLACK)

def draw_enemy(x, y, etype):
    x = int(x); y = int(y)
    c = ENEMY_COLS[etype]
    if etype == 0:   # basic: classic alien
        tft.fill_rect(x+2, y,   8, 2, c)
        tft.fill_rect(x,   y+2, 12,2, c)
        tft.fill_rect(x+2, y+4, 8, 2, c)
        tft.fill_rect(x+3, y+6, 6, 2, c)
    elif etype == 1: # zigzag: UFO
        tft.fill_rect(x+3, y,   6, 2, c)
        tft.fill_rect(x,   y+2, 12,4, c)
        tft.fill_rect(x+4, y+3, 4, 2, DGRAY)   # cockpit
        tft.fill_rect(x+3, y+6, 6, 2, c)
    else:            # diver: dart shape
        tft.fill_rect(x+4, y,   4, 2, c)
        tft.fill_rect(x+2, y+2, 8, 2, c)
        tft.fill_rect(x,   y+4, 12,2, c)
        tft.fill_rect(x+2, y+6, 8, 2, c)

def erase_enemy(x, y):
    tft.fill_rect(int(x), int(y), ENE_W, ENE_H, BLACK)

def draw_bullet(x, y):
    tft.fill_rect(x, y, BULL_W, BULL_H, CYAN)

def erase_bullet(x, y):
    tft.fill_rect(x, y, BULL_W, BULL_H, BLACK)

def draw_ebullet(x, y):
    tft.fill_rect(int(x), int(y), EBULL_W, EBULL_H, RED)

def erase_ebullet(x, y):
    tft.fill_rect(int(x), int(y), EBULL_W, EBULL_H, BLACK)

def draw_explosion(x, y):
    tft.fill_rect(int(x),   int(y),   EXP_W,     EXP_H,     ORANGE)
    tft.fill_rect(int(x)+2, int(y)+2, EXP_W - 4, EXP_H - 4, YELLOW)

def erase_explosion(x, y):
    tft.fill_rect(int(x), int(y), EXP_W, EXP_H, BLACK)
    redraw_stars_in(int(x), int(y), EXP_W, EXP_H)

# ── Stars ─────────────────────────────────────────────────────────────────────
STARS = []

def make_stars():
    global STARS
    STARS = [(random.randint(0, W-1), random.randint(PLAY_TOP, H-1)) for _ in range(30)]

def draw_stars():
    for sx, sy in STARS:
        tft.pixel(sx, sy, STAR_C)

def redraw_stars_in(rx, ry, rw, rh):
    for sx, sy in STARS:
        if rx <= sx < rx+rw and ry <= sy < ry+rh:
            tft.pixel(sx, sy, STAR_C)

# ── HUD ───────────────────────────────────────────────────────────────────────
def draw_hud(score, hi, wave, lives, bombs):
    tft.fill_rect(0, 0, W, HUD_H, BLACK)
    tft.text(font, "S:{:05d}".format(score), 2,  2, WHITE,  BLACK)
    tft.text(font, "W:{:02d}".format(wave),  98,  2, CYAN,   BLACK)
    tft.text(font, "L:{}".format(lives),    136,  2, GREEN,  BLACK)
    tft.text(font, "B:{}".format(bombs),    168,  2, YELLOW, BLACK)
    tft.text(font, "H:{:05d}".format(hi),   178,  2, GRAY,   BLACK)
    tft.hline(0, HUD_H - 1, W, DGRAY)

# ── Enemy spawn ───────────────────────────────────────────────────────────────
def spawn_enemy(wave, ship_x):
    etype = random.randint(0, min(2, wave))
    x     = random.randint(0, W - ENE_W)
    y     = PLAY_TOP - ENE_H
    spd_y = 0.8 + wave * 0.15
    if etype == 0:
        dx, dy = 0.0, spd_y
    elif etype == 1:
        dx, dy = 1.5, spd_y * 0.7
    else:
        # Diver: move toward player x
        dx = 1.0 if ship_x > x else -1.0
        dy = spd_y * 0.9
    shoot_cd = random.randint(30, 80)
    osc      = random.randint(0, 63)
    return [x, y, dx, dy, etype, shoot_cd, osc]

# ── Bomb effect ───────────────────────────────────────────────────────────────
def do_bomb(enemies, bullets_e):
    # Flash white
    tft.fill_rect(0, PLAY_TOP, W, H - PLAY_TOP, WHITE)
    time.sleep_ms(80)
    tft.fill_rect(0, PLAY_TOP, W, H - PLAY_TOP, BLACK)
    draw_stars()
    draw_ship(0)   # placeholder — actual ship drawn each tick anyway
    return [], []  # clear enemies and enemy bullets

# ── Main game ─────────────────────────────────────────────────────────────────
def game(high_score=0):
    make_stars()
    tft.fill(BLACK)
    draw_stars()

    score     = 0
    wave      = 1
    lives     = 3
    bombs     = 1
    kills     = 0
    ship_x    = W // 2 - SHIP_W // 2

    bullets   = []   # [x, y]
    ebullets  = []   # [x, y, dx, dy]
    enemies   = []   # [x, y, dx, dy, etype, shoot_cd, osc]
    explosions= []   # [x, y, timer]

    max_ene   = 3 + wave
    spawn_cd  = 20
    last_tick = time.ticks_ms()
    last_shot = 0
    hud_dirty = True

    draw_ship(ship_x)
    draw_hud(score, high_score, wave, lives, bombs)

    while True:
        now = time.ticks_ms()
        if time.ticks_diff(now, last_tick) < TICK_MS:
            time.sleep_ms(5)
            continue
        last_tick = now

        held = keys.read()
        btn  = keys.pressed()

        # ── Move ship ─────────────────────────────────────────────────────
        erase_ship(ship_x)
        if held == LEFT:
            ship_x = max(0, ship_x - SHIP_SPD * 2)
        elif held == RIGHT:
            ship_x = min(W - SHIP_W, ship_x + SHIP_SPD * 2)

        # ── Shoot ─────────────────────────────────────────────────────────
        if held == ACTION and len(bullets) < MAX_BULLS and time.ticks_diff(now, last_shot) >= SHOT_CD:
            bx = ship_x + SHIP_W // 2 - BULL_W // 2
            by = SHIP_Y - BULL_H
            bullets.append([bx, by])
            last_shot = now

        # ── Bomb ──────────────────────────────────────────────────────────
        if btn == UP and bombs > 0:
            bombs -= 1
            # Erase everything before bomb clears
            for e in enemies:    erase_enemy(e[0], int(e[1]))
            for b in ebullets:   erase_ebullet(b[0], int(b[1]))
            for ex in explosions: erase_explosion(ex[0], ex[1])
            enemies, ebullets = do_bomb([], [])
            explosions = []
            hud_dirty = True

        # ── Move bullets ──────────────────────────────────────────────────
        live_bulls = []
        for b in bullets:
            erase_bullet(b[0], b[1])
            b[1] -= BULL_SPD
            if b[1] >= PLAY_TOP:
                live_bulls.append(b)
            else:
                redraw_stars_in(b[0], b[1] + BULL_SPD, BULL_W, BULL_SPD)
        bullets = live_bulls

        # ── Move enemy bullets ─────────────────────────────────────────────
        live_eb = []
        for b in ebullets:
            erase_ebullet(b[0], int(b[1]))
            b[1] += b[3]
            b[0] += b[2]
            if PLAY_TOP <= int(b[1]) <= H:
                live_eb.append(b)
        ebullets = live_eb

        # ── Move enemies ──────────────────────────────────────────────────
        live_ene = []
        kills_this_tick = []
        for e in enemies:
            erase_enemy(e[0], int(e[1]))
            e[1] += e[3]

            if e[4] == 1:   # zigzag: oscillate dx
                e[6] = (e[6] + 3) % 128
                if e[6] < 64:
                    e[0] += e[2]
                else:
                    e[0] -= e[2]
                e[0] = max(0, min(W - ENE_W, e[0]))
            elif e[4] == 2: # diver: track player x
                if ship_x > e[0]: e[0] += abs(e[2])
                elif ship_x < e[0]: e[0] -= abs(e[2])

            # Despawn past bottom
            if int(e[1]) > H:
                continue

            # Enemy shoots
            e[5] -= 1
            if e[5] <= 0:
                e[5] = random.randint(30, 70)
                ex_c = int(e[0]) + ENE_W // 2 - EBULL_W // 2
                ey_c = int(e[1]) + ENE_H
                # Aim loosely at player
                tdx = 1 if ship_x + SHIP_W//2 > ex_c else -1
                ebullets.append([ex_c, float(ey_c), float(tdx * 0.5), float(EBULL_SPD)])

            live_ene.append(e)
        enemies = live_ene

        # ── Bullet vs enemy collision ──────────────────────────────────────
        b_kill = set()
        e_kill = set()
        for bi, b in enumerate(bullets):
            for ei, e in enumerate(enemies):
                if (b[0] < e[0]+ENE_W and b[0]+BULL_W > e[0] and
                    b[1] < int(e[1])+ENE_H and b[1]+BULL_H > int(e[1])):
                    b_kill.add(bi)
                    e_kill.add(ei)
                    pts = ENE_SCORE[e[4]] * wave
                    score += pts
                    if score > high_score: high_score = score
                    explosions.append([e[0], int(e[1]), 3])
                    kills += 1
                    hud_dirty = True

        bullets = [b for i, b in enumerate(bullets) if i not in b_kill]
        enemies = [e for i, e in enumerate(enemies) if i not in e_kill]

        # ── Wave advance ───────────────────────────────────────────────────
        if kills >= ENE_KILLS * wave:
            wave += 1
            bombs = min(3, bombs + 1)
            max_ene = 3 + wave
            hud_dirty = True
            # Flash wave message
            tft.text(font, "WAVE {:02d}!".format(wave), 80, 120, CYAN, BLACK)
            time.sleep_ms(700)
            tft.fill_rect(80, 120, 88, 16, BLACK)
            redraw_stars_in(80, 120, 88, 16)

        # ── Enemy bullet vs player ─────────────────────────────────────────
        dead = False
        for b in ebullets:
            bx, by = b[0], int(b[1])
            if (bx < ship_x+SHIP_W and bx+EBULL_W > ship_x and
                by < SHIP_Y+SHIP_H and by+EBULL_H > SHIP_Y+2):
                dead = True
                break

        # ── Enemy vs player collision ──────────────────────────────────────
        if not dead:
            for e in enemies:
                ex, ey = e[0], int(e[1])
                if (ex < ship_x+SHIP_W and ex+ENE_W > ship_x and
                    ey < SHIP_Y+SHIP_H and ey+ENE_H > SHIP_Y):
                    dead = True
                    break

        if dead:
            erase_ship(ship_x)
            tft.fill_rect(ship_x, SHIP_Y, SHIP_W, SHIP_H, ORANGE)
            time.sleep_ms(400)
            lives -= 1
            hud_dirty = True
            if lives <= 0:
                return score, high_score
            # Clear screen for respawn
            tft.fill_rect(0, PLAY_TOP, W, H - PLAY_TOP, BLACK)
            draw_stars()
            bullets  = []
            ebullets = []
            enemies  = []
            explosions = []

        # ── Spawn enemies ──────────────────────────────────────────────────
        spawn_cd -= 1
        if spawn_cd <= 0 and len(enemies) < max_ene:
            spawn_cd = max(8, 30 - wave * 2)
            enemies.append(spawn_enemy(wave, ship_x))

        # ── Explosions ─────────────────────────────────────────────────────
        live_exp = []
        for ex in explosions:
            ex[2] -= 1
            if ex[2] > 0:
                draw_explosion(ex[0], ex[1])
                live_exp.append(ex)
            else:
                erase_explosion(ex[0], ex[1])
        explosions = live_exp

        # ── Draw frame ────────────────────────────────────────────────────
        for e in enemies:
            draw_enemy(e[0], int(e[1]), e[4])
        for b in bullets:
            draw_bullet(b[0], b[1])
        for b in ebullets:
            draw_ebullet(b[0], int(b[1]))
        draw_ship(ship_x)

        if hud_dirty:
            draw_hud(score, high_score, wave, lives, bombs)
            hud_dirty = False

    return score, high_score

# ── Wait helper ───────────────────────────────────────────────────────────────
def wait_for_action_or_menu():
    while True:
        btn = keys.pressed()
        if btn == ACTION: return
        if btn == UP:     raise SystemExit
        time.sleep_ms(50)

# ── Entry point ───────────────────────────────────────────────────────────────
high = scores.get('SHOOTER')
while True:
    tft.fill(BLACK)
    tft.text(font, "SPACE SHOOTER",   16,  60, CYAN,   BLACK)
    tft.text(font, "L/R = move",      24,  88, WHITE,  BLACK)
    tft.text(font, "ACTION = fire",   24, 104, WHITE,  BLACK)
    tft.text(font, "UP = bomb",       24, 120, YELLOW, BLACK)
    tft.text(font, "3 lives, 1 bomb", 24, 136, GRAY,   BLACK)
    tft.text(font, "ACTION to play",  24, 164, WHITE,  BLACK)
    tft.text(font, "UP     = menu",   24, 180, GRAY,   BLACK)
    tft.text(font, "HI:{:05d}".format(high), 56, 204, YELLOW, BLACK)

    wait_for_action_or_menu()

    score, high = game(high)
    scores.save('SHOOTER', high)

    tft.fill_rect(28, 95, 184, 50, BLACK)
    tft.rect(28, 95, 184, 50, GRAY)
    tft.text(font, "  GAME OVER",                        36, 103, RED,    BLACK)
    tft.text(font, "S:{:05d} H:{:05d}".format(score, high), 36, 121, YELLOW, BLACK)
    time.sleep_ms(1200)

    tft.fill_rect(20, 158, 200, 36, BLACK)
    tft.text(font, "ACTION = retry", 28, 162, WHITE, BLACK)
    tft.text(font, "UP     = menu",  28, 178, GRAY,  BLACK)

    wait_for_action_or_menu()
