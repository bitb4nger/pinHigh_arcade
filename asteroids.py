# asteroids.py — Asteroids clone
# Pi Pico 2 + ST7789 240x240 + Keyes_AD_Key
#
# Controls:
#   LEFT/RIGHT = rotate ship
#   UP         = thrust
#   ACTION     = fire
#   DOWN       = hyperspace (random teleport)
#
# On start/game over:
#   ACTION = play/retry  |  UP = menu

import machine
import st7789py as st7789
import vga2_8x16 as font
import time
import random
import math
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
GRAY    = st7789.color565( 80,  80,  80)
DGRAY   = st7789.color565( 30,  30,  30)
CYAN    = st7789.color565(  0, 220, 220)
YELLOW  = st7789.color565(220, 210,   0)
RED     = st7789.color565(210,  40,  40)
ORANGE  = st7789.color565(230, 115,   0)
GREEN   = st7789.color565( 50, 190,  50)
STAR_C  = st7789.color565( 60,  60,  60)
THRUST_C= st7789.color565(255, 140,   0)

# ── Layout ────────────────────────────────────────────────────────────────────
W      = 240
H      = 240
HUD_H  = 20

# ── Config ────────────────────────────────────────────────────────────────────
ROT_SPD    = 0.18      # radians per tick
THRUST_PWR = 0.22
DRAG       = 0.97      # velocity damping
MAX_SPD    = 4.5
BULLET_SPD = 7.0
BULLET_TTL = 38        # ticks before bullet expires
MAX_BULLS  = 4
SHOT_CD    = 280       # ms between shots
INVULN_MS  = 2200      # invulnerability after respawn
HYPER_CD   = 3000      # ms between hyperspace jumps
EXTRA_LIFE = 10000     # score for bonus life
TICK_MS    = 40        # ~25 fps

# Asteroid sizes: [radius, speed_range, points, splits_into]
AST_LARGE  = 0
AST_MEDIUM = 1
AST_SMALL  = 2
AST_R      = [18, 10, 5]
AST_SPD    = [(0.4, 1.2), (0.8, 1.8), (1.2, 2.8)]
AST_PTS    = [20, 50, 100]

keys = Keys()

# ── Math helpers ──────────────────────────────────────────────────────────────
def wrap(v, lo, hi):
    r = hi - lo
    while v < lo: v += r
    while v >= hi: v -= r
    return v

def dist(ax, ay, bx, by):
    return math.sqrt((ax-bx)**2 + (ay-by)**2)

# ── Line drawing (Bresenham) ──────────────────────────────────────────────────
def draw_line(x0, y0, x1, y1, color):
    x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
    dx = abs(x1 - x0); dy = abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    while True:
        if 0 <= x0 < W and HUD_H <= y0 < H:
            tft.pixel(x0, y0, color)
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy; x0 += sx
        if e2 < dx:
            err += dx; y0 += sy

def draw_poly(points, color):
    n = len(points)
    for i in range(n):
        x0, y0 = points[i]
        x1, y1 = points[(i + 1) % n]
        draw_line(x0, y0, x1, y1, color)

# ── Ship ──────────────────────────────────────────────────────────────────────
SHIP_R   = 7    # nose distance from center
SHIP_BOX = SHIP_R + 4   # half-size of bounding box used for erase

def ship_points(x, y, angle):
    nose  = (x + math.cos(angle) * SHIP_R,
             y + math.sin(angle) * SHIP_R)
    left  = (x + math.cos(angle + 2.5) * SHIP_R * 0.8,
             y + math.sin(angle + 2.5) * SHIP_R * 0.8)
    right = (x + math.cos(angle - 2.5) * SHIP_R * 0.8,
             y + math.sin(angle - 2.5) * SHIP_R * 0.8)
    return [nose, left, right]

def draw_ship(x, y, angle, color=WHITE):
    pts = ship_points(x, y, angle)
    n   = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        draw_line(x0,   y0,   x1,   y1,   color)
        draw_line(x0+1, y0,   x1+1, y1,   color)   # thicken horizontal
        draw_line(x0,   y0+1, x1,   y1+1, color)   # thicken vertical

def draw_thrust(x, y, angle, color=THRUST_C):
    tx  = x - math.cos(angle) * (SHIP_R + 1)
    ty  = y - math.sin(angle) * (SHIP_R + 1)
    tx2 = x - math.cos(angle) * (SHIP_R + 5)
    ty2 = y - math.sin(angle) * (SHIP_R + 5)
    draw_line(tx, ty, tx2, ty2, color)
    draw_line(tx+1, ty, tx2+1, ty2, color)

def erase_ship(x, y):
    """Erase ship using a clean bounding box — no angle needed."""
    bx = int(x) - SHIP_BOX
    by = int(y) - SHIP_BOX
    bw = SHIP_BOX * 2
    bh = SHIP_BOX * 2
    tft.fill_rect(max(0, bx), max(HUD_H, by), bw, bh, BLACK)
    # Redraw any stars that were inside the erased box
    for sx2, sy2 in STARS:
        if bx <= sx2 < bx + bw and by <= sy2 < by + bh:
            tft.pixel(sx2, sy2, STAR_C)

# ── Asteroids ─────────────────────────────────────────────────────────────────
# Each asteroid: [x, y, dx, dy, size, shape_seed]
# Shape is a rough polygon approximated from radius + random offsets per vertex

NUM_VERTS = 8

def make_jitter():
    """Generate random vertex jitter values for an asteroid shape."""
    return [random.uniform(0.65, 1.0) for _ in range(NUM_VERTS)]

def ast_points(x, y, size, jitter):
    r   = AST_R[size]
    pts = []
    for i in range(NUM_VERTS):
        angle = (i / NUM_VERTS) * math.pi * 2
        px = x + math.cos(angle) * r * jitter[i]
        py = y + math.sin(angle) * r * jitter[i]
        pts.append((px, py))
    return pts

def draw_asteroid(x, y, size, jitter, color=GRAY):
    draw_poly(ast_points(x, y, size, jitter), color)

def erase_asteroid(x, y, size, jitter):
    draw_asteroid(x, y, size, jitter, BLACK)

def make_asteroid(size, x=None, y=None, wave=1):
    if x is None:
        while True:
            x = random.uniform(0, W)
            y = random.uniform(HUD_H, H)
            if dist(x, y, W/2, H/2) > 50:
                break
    spd = random.uniform(*AST_SPD[size])
    ang = random.uniform(0, math.pi * 2)
    dx  = math.cos(ang) * spd * (1 + wave * 0.05)
    dy  = math.sin(ang) * spd * (1 + wave * 0.05)
    return [x, y, dx, dy, size, make_jitter()]

def split_asteroid(ast, wave=1):
    size = ast[4]
    if size >= AST_SMALL:
        return []
    return [make_asteroid(size + 1, ast[0], ast[1], wave) for _ in range(2)]

# ── Stars ─────────────────────────────────────────────────────────────────────
STARS = []

def make_stars():
    global STARS
    STARS = [(random.randint(0, W-1), random.randint(HUD_H, H-1)) for _ in range(25)]

def draw_stars():
    for sx, sy in STARS:
        tft.pixel(sx, sy, STAR_C)

# ── HUD ───────────────────────────────────────────────────────────────────────
def draw_hud(score, hi, wave, lives, extra_at):
    tft.fill_rect(0, 0, W, HUD_H, BLACK)
    tft.text(font, "S:{:05d}".format(score), 2,  2, WHITE, BLACK)
    tft.text(font, "W:{:02d}".format(wave),  110, 2, CYAN,  BLACK)
    # Draw lives as little ship icons
    for i in range(lives):
        lx = 148 + i * 18
        draw_line(lx+4, 2, lx,   10, WHITE)
        draw_line(lx+4, 2, lx+8, 10, WHITE)
        draw_line(lx+1, 9, lx+7, 9,  WHITE)
    tft.text(font, "H:{:05d}".format(hi), 160, 2, DGRAY, BLACK)

# ── Explosion ─────────────────────────────────────────────────────────────────
def draw_explosion(x, y, radius, color=ORANGE):
    r = int(radius)
    tft.fill_rect(int(x)-r, int(y)-r, r*2, r*2, color)

def do_explosion(x, y, size):
    r = AST_R[size] + 2
    draw_explosion(x, y, r, ORANGE)
    time.sleep_ms(40)
    draw_explosion(x, y, r, BLACK)

# ── Main game ─────────────────────────────────────────────────────────────────
def game(high_score=0):
    make_stars()
    tft.fill(BLACK)
    draw_stars()

    score      = 0
    wave       = 1
    lives      = 3
    next_extra = EXTRA_LIFE

    # Ship state
    sx    = float(W // 2)
    sy    = float(H // 2)
    sdx   = 0.0
    sdy   = 0.0
    angle = -math.pi / 2   # pointing up
    thrusting   = False
    invuln_end  = 0
    hyper_end   = 0
    alive       = True

    bullets    = []   # [x, y, dx, dy, ttl]
    asteroids  = [make_asteroid(AST_LARGE, wave=wave) for _ in range(4)]

    last_tick  = time.ticks_ms()
    last_shot  = 0
    hud_dirty  = True

    for a in asteroids:
        draw_asteroid(a[0], a[1], a[4], a[5])
    draw_ship(sx, sy, angle)
    draw_hud(score, high_score, wave, lives, next_extra)

    while True:
        now = time.ticks_ms()
        if time.ticks_diff(now, last_tick) < TICK_MS:
            time.sleep_ms(5)
            continue
        last_tick = now

        held = keys.read()
        btn  = keys.pressed()

        invulnerable = time.ticks_diff(now, invuln_end) < 0
        # Blink ship while invulnerable
        show_ship = (not invulnerable) or ((now // 150) % 2 == 0)

        # ── Input ─────────────────────────────────────────────────────────
        erase_ship(sx, sy)

        if held == LEFT:
            angle -= ROT_SPD
        elif held == RIGHT:
            angle += ROT_SPD

        new_thrust = (held == UP)
        if new_thrust:
            sdx += math.cos(angle) * THRUST_PWR
            sdy += math.sin(angle) * THRUST_PWR
            spd  = math.sqrt(sdx*sdx + sdy*sdy)
            if spd > MAX_SPD:
                sdx = sdx / spd * MAX_SPD
                sdy = sdy / spd * MAX_SPD

        if held == ACTION and time.ticks_diff(now, last_shot) >= SHOT_CD:
            if len(bullets) < MAX_BULLS:
                bx = sx + math.cos(angle) * (SHIP_R + 2)
                by = sy + math.sin(angle) * (SHIP_R + 2)
                bullets.append([bx, by,
                                 math.cos(angle) * BULLET_SPD + sdx,
                                 math.sin(angle) * BULLET_SPD + sdy,
                                 BULLET_TTL])
                last_shot = now
                sfx.shoot()

        if btn == DOWN and time.ticks_diff(now, hyper_end) >= 0:
            erase_ship(sx, sy)
            sx = random.uniform(20, W - 20)
            sy = random.uniform(HUD_H + 20, H - 20)
            sdx = 0.0; sdy = 0.0
            invuln_end = now + INVULN_MS
            hyper_end  = now + HYPER_CD
            sfx.bounce()
            hud_dirty = True

        # ── Physics ───────────────────────────────────────────────────────
        sdx *= DRAG;  sdy *= DRAG
        sx   = wrap(sx + sdx, 0, W)
        sy   = wrap(sy + sdy, HUD_H, H)

        # ── Move bullets ──────────────────────────────────────────────────
        live_bulls = []
        for b in bullets:
            tft.pixel(int(b[0]), int(b[1]), BLACK)
            b[0] = wrap(b[0] + b[2], 0, W)
            b[1] = wrap(b[1] + b[3], HUD_H, H)
            b[4] -= 1
            if b[4] > 0:
                live_bulls.append(b)
        bullets = live_bulls

        # ── Move asteroids ────────────────────────────────────────────────
        new_asts = []
        for a in asteroids:
            erase_asteroid(a[0], a[1], a[4], a[5])
            a[0] = wrap(a[0] + a[2], 0, W)
            a[1] = wrap(a[1] + a[3], HUD_H, H)
            new_asts.append(a)
        asteroids = new_asts

        # ── Bullet vs asteroid ────────────────────────────────────────────
        b_kill = set()
        a_kill = set()
        new_children = []
        for bi, b in enumerate(bullets):
            for ai, a in enumerate(asteroids):
                if ai in a_kill: continue
                if dist(b[0], b[1], a[0], a[1]) < AST_R[a[4]] + 2:
                    b_kill.add(bi)
                    a_kill.add(ai)
                    pts = AST_PTS[a[4]] * wave
                    score += pts
                    if score > high_score: high_score = score
                    if score >= next_extra:
                        lives += 1
                        next_extra += EXTRA_LIFE
                        sfx.level_up()
                    else:
                        sfx.explosion()
                    do_explosion(a[0], a[1], a[4])
                    new_children.extend(split_asteroid(a, wave))
                    hud_dirty = True

        bullets   = [b for i, b in enumerate(bullets)   if i not in b_kill]
        asteroids = [a for i, a in enumerate(asteroids) if i not in a_kill]
        asteroids.extend(new_children)

        # ── Ship vs asteroid ──────────────────────────────────────────────
        if not invulnerable:
            for a in asteroids:
                if dist(sx, sy, a[0], a[1]) < AST_R[a[4]] + SHIP_R - 2:
                    sfx.die()
                    do_explosion(sx, sy, AST_MEDIUM)
                    lives -= 1
                    hud_dirty = True
                    if lives <= 0:
                        return score, high_score
                    # Respawn center
                    sx, sy   = float(W//2), float(H//2)
                    sdx, sdy = 0.0, 0.0
                    angle    = -math.pi / 2
                    bullets  = []
                    invuln_end = now + INVULN_MS
                    break

        # ── Wave clear ────────────────────────────────────────────────────
        if len(asteroids) == 0:
            sfx.level_up()
            tft.text(font, "WAVE {:02d}!".format(wave + 1), 76, 120, CYAN, BLACK)
            time.sleep_ms(900)
            tft.fill_rect(76, 120, 96, 16, BLACK)
            draw_stars()
            wave += 1
            hud_dirty = True
            count = min(4 + wave, 10)
            asteroids = [make_asteroid(AST_LARGE, wave=wave) for _ in range(count)]
            bullets = []

        # ── Draw frame ────────────────────────────────────────────────────
        for b in bullets:
            tft.pixel(int(b[0]), int(b[1]), YELLOW)

        for a in asteroids:
            draw_asteroid(a[0], a[1], a[4], a[5])

        if show_ship:
            draw_ship(sx, sy, angle)
            if new_thrust:
                draw_thrust(sx, sy, angle)

        if hud_dirty:
            draw_hud(score, high_score, wave, lives, next_extra)
            hud_dirty = False

    return score, high_score

# ── Wait helper ───────────────────────────────────────────────────────────────
def wait_for_action_or_menu():
    while True:
        btn = keys.pressed()
        if btn == ACTION:
            sfx.menu_select()
            return
        if btn == UP:
            raise SystemExit
        time.sleep_ms(50)

# ── Entry point ───────────────────────────────────────────────────────────────
high = scores.get('ASTEROIDS')
while True:
    tft.fill(BLACK)
    # Draw a decorative asteroid outline on title screen
    for i in range(8):
        a0 = (i     / 8) * math.pi * 2
        a1 = ((i+1) / 8) * math.pi * 2
        draw_line(120 + math.cos(a0)*22, 72 + math.sin(a0)*18,
                  120 + math.cos(a1)*22, 72 + math.sin(a1)*18, GRAY)

    tft.text(font, "ASTEROIDS",      48,  96, WHITE,  BLACK)
    tft.text(font, "L/R  = rotate",  24, 120, WHITE,  BLACK)
    tft.text(font, "UP   = thrust",  24, 136, WHITE,  BLACK)
    tft.text(font, "ACT  = fire",    24, 152, WHITE,  BLACK)
    tft.text(font, "DOWN = hyper",   24, 168, CYAN,   BLACK)
    tft.text(font, "ACTION to play", 24, 192, WHITE,  BLACK)
    tft.text(font, "UP     = menu",  24, 208, GRAY,   BLACK)
    tft.text(font, "HI:{:05d}".format(high), 56, 224, YELLOW, BLACK)

    wait_for_action_or_menu()

    score, high = game(high)
    scores.save('ASTEROIDS', high)
    sfx.game_over()

    tft.fill_rect(28, 100, 184, 50, BLACK)
    tft.rect(28, 100, 184, 50, GRAY)
    tft.text(font, "  GAME OVER",                        36, 108, RED,    BLACK)
    tft.text(font, "S:{:05d} H:{:05d}".format(score, high), 36, 126, YELLOW, BLACK)
    time.sleep_ms(1200)

    tft.fill_rect(20, 163, 200, 36, BLACK)
    tft.text(font, "ACTION = retry", 28, 167, WHITE, BLACK)
    tft.text(font, "UP     = menu",  28, 183, GRAY,  BLACK)

    wait_for_action_or_menu()
