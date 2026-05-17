# seaquest.py — Seaquest-inspired submarine game
# Pi Pico 2 + ST7789 240x240 + Keyes_AD_Key
#
# Controls:
#   LEFT/RIGHT = move horizontal
#   UP/DOWN    = move vertical
#   ACTION     = fire torpedoes (both directions, with cooldown)
#
# On start/game over screen:
#   ACTION = play/retry  |  UP = return to menu

import machine
import st7789py as st7789
import vga2_8x16 as font
import time
import random
from keys import Keys, UP, DOWN, LEFT, RIGHT, ACTION, NONE
import scores
import sfx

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
DGRAY   = st7789.color565( 20,  20,  20)
WATER   = st7789.color565(  0,  80, 180)   # bright blue water
SURF_C  = st7789.color565( 80, 170, 230)   # surface shimmer
SKY_C   = st7789.color565(120, 190, 230)   # sky
SAND_C  = st7789.color565(180, 145,  70)   # seafloor
SANDD   = st7789.color565(140, 110,  50)   # seafloor shadow
SUB_C   = st7789.color565(190, 185,  50)   # player sub hull
WIN_C   = st7789.color565( 80, 200, 230)   # sub windows
TORP_C  = st7789.color565(255, 240,  80)   # player torpedo
FISH_C  = st7789.color565( 50, 210,  80)   # fish (green)
ESUB_C  = st7789.color565(200,  40,  40)   # enemy sub (red)
ETORP_C = st7789.color565(255,  80,  80)   # enemy torpedo
DIV_C   = st7789.color565( 40, 160, 255)   # diver suit — bright blue
SKIN    = st7789.color565(255, 200, 155)   # diver skin
YELLOW  = st7789.color565(220, 200,   0)
RED     = st7789.color565(200,  40,  40)
CYAN    = st7789.color565(  0, 220, 220)
GREEN   = st7789.color565( 50, 180,  50)
ORANGE  = st7789.color565(220, 120,   0)

# ── Layout ────────────────────────────────────────────────────────────────────
W         = 240
H         = 240
HUD_H     = 26
SURF_Y    = HUD_H + 8
FLOOR_Y   = 224
PLAY_TOP  = SURF_Y + 4
PLAY_BOT  = FLOOR_Y - 2

# ── Sprite dimensions ─────────────────────────────────────────────────────────
SUB_W  = 22;  SUB_H  = 9
FISH_W = 12;  FISH_H = 6
ESUB_W = 20;  ESUB_H = 7
DIV_W  = 6;   DIV_H  = 10
TORP_W = 8;   TORP_H = 2
ETORP_W= 6;   ETORP_H= 2

# ── Config ────────────────────────────────────────────────────────────────────
SUB_SPD   = 2
TORP_SPD  = 6
ETORP_SPD = 3
FISH_SPD  = 1
ESUB_SPD  = 1
MAX_CARRY = 6
MAX_TORPS = 6
SHOT_CD   = 380
OXY_DRAIN = 0.05    # ~80% faster than original 0.028
OXY_WAVE  = 0.007   # extra per wave (scaled to match)
OXY_FILL  = 1.2     # oxygen gained per tick while surfaced
OXY_WARN  = 25.0    # threshold for low oxygen warning sound
TICK_MS   = 40

keys = Keys()

# ── Sprite drawing ────────────────────────────────────────────────────────────
def draw_sub(x, y):
    tft.fill_rect(x,    y+3, SUB_W, 5, SUB_C)
    tft.fill_rect(x+7,  y,   5,     4, SUB_C)
    tft.fill_rect(x+3,  y+4, 3,     2, WIN_C)
    tft.fill_rect(x+15, y+4, 3,     2, WIN_C)

def erase_sub(x, y):
    tft.fill_rect(x, y, SUB_W, SUB_H, WATER)

def draw_fish(x, y, dx):
    tft.fill_rect(x+2, y+1, 8, 4, FISH_C)
    if dx > 0:
        tft.fill_rect(x, y,   3, 2, FISH_C)
        tft.fill_rect(x, y+4, 3, 2, FISH_C)
        tft.pixel(x+9, y+2, BLACK)
    else:
        tft.fill_rect(x+9, y,   3, 2, FISH_C)
        tft.fill_rect(x+9, y+4, 3, 2, FISH_C)
        tft.pixel(x+2, y+2, BLACK)

def erase_fish(x, y):
    tft.fill_rect(x, y, FISH_W, FISH_H, WATER)

def draw_esub(x, y):
    tft.fill_rect(x,    y+2, ESUB_W, 4, ESUB_C)
    tft.fill_rect(x+6,  y,   5,      3, ESUB_C)
    tft.fill_rect(x+3,  y+3, 2,      2, BLACK)
    tft.fill_rect(x+14, y+3, 2,      2, BLACK)

def erase_esub(x, y):
    tft.fill_rect(x, y, ESUB_W, ESUB_H, WATER)

def draw_diver(x, y):
    tft.fill_rect(x+1, y,   4, 3, SKIN)     # head
    tft.fill_rect(x+2, y+3, 2, 4, DIV_C)   # body (blue suit)
    tft.hline(x,   y+5, DIV_W, DIV_C)      # arms (blue)
    tft.hline(x,   y+8, DIV_W, DIV_C)      # legs (blue)

def erase_diver(x, y):
    tft.fill_rect(x, y, DIV_W, DIV_H, WATER)

def draw_torp(x, y):
    tft.fill_rect(x, y, TORP_W, TORP_H, TORP_C)

def erase_torp(x, y):
    tft.fill_rect(x, y, TORP_W, TORP_H, WATER)

def draw_etorp(x, y):
    tft.fill_rect(x, y, ETORP_W, ETORP_H, ETORP_C)

def erase_etorp(x, y):
    tft.fill_rect(x, y, ETORP_W, ETORP_H, WATER)

# ── Background ────────────────────────────────────────────────────────────────
def draw_bg():
    tft.fill_rect(0, HUD_H,    W, SURF_Y - HUD_H,      SKY_C)
    tft.fill_rect(0, SURF_Y,   W, 3,                    SURF_C)
    tft.fill_rect(0, SURF_Y+3, W, FLOOR_Y - SURF_Y - 3, WATER)
    tft.fill_rect(0, FLOOR_Y,  W, H - FLOOR_Y,          SAND_C)
    tft.hline(0, FLOOR_Y, W, SANDD)

def redraw_surface_line():
    tft.fill_rect(0, SURF_Y, W, 3, SURF_C)

# ── HUD ───────────────────────────────────────────────────────────────────────
def draw_hud(score, hi, wave, carried, oxy):
    tft.fill_rect(0, 0, W, HUD_H, BLACK)
    tft.text(font, "S:{:05d}".format(score),           2,  2, WHITE,  BLACK)
    tft.text(font, "W:{:02d}".format(wave),          130,  2, CYAN,   BLACK)
    tft.text(font, "D:{}/{}".format(carried, MAX_CARRY), 170, 2, YELLOW, BLACK)
    ox_w = 112
    ox_x = 2
    ox_y = 14
    tft.fill_rect(ox_x, ox_y, ox_w, 8, DGRAY)
    fill = int(ox_w * max(0.0, oxy) / 100.0)
    oc = GREEN if oxy > 40 else (YELLOW if oxy > 20 else RED)
    if fill > 0:
        tft.fill_rect(ox_x, ox_y, fill, 8, oc)
    tft.rect(ox_x, ox_y, ox_w, 8, GRAY)
    tft.text(font, "HI:{:05d}".format(hi), 120, 14, GRAY, BLACK)

# ── Collision ─────────────────────────────────────────────────────────────────
def overlaps(ax, ay, aw, ah, bx, by, bw, bh):
    return ax < bx+bw and ax+aw > bx and ay < by+bh and ay+ah > by

# ── Wave helpers ──────────────────────────────────────────────────────────────
def spawn_fish(wave):
    side = random.randint(0, 1)
    x    = 0 if side == 0 else W - FISH_W
    y    = random.randint(PLAY_TOP + 10, FLOOR_Y - FISH_H - 10)
    spd  = FISH_SPD + (wave - 1) // 3
    dx   = spd if side == 0 else -spd
    return [x, y, dx, 0, 0]

def spawn_esub(wave):
    side = random.randint(0, 1)
    x    = 0 if side == 0 else W - ESUB_W
    y    = random.randint(PLAY_TOP + 10, FLOOR_Y - ESUB_H - 10)
    dx   = ESUB_SPD if side == 0 else -ESUB_SPD
    return [x, y, dx, 1, random.randint(40, 80)]

def initial_enemies(wave):
    enemies = []
    for _ in range(2 + wave):
        enemies.append(spawn_fish(wave))
    for _ in range(wave // 2):
        enemies.append(spawn_esub(wave))
    return enemies

def initial_divers():
    divers = []
    for _ in range(3):
        x = random.randint(10, W - DIV_W - 10)
        y = random.randint(PLAY_TOP + 30, FLOOR_Y - DIV_H - 15)
        divers.append([x, y, True])
    return divers

def show_wave_msg(wave):
    tft.fill_rect(70, 110, 110, 20, WATER)
    tft.text(font, "-- WAVE {:02d} --".format(wave), 72, 113, CYAN, WATER)
    time.sleep_ms(900)
    tft.fill_rect(70, 110, 110, 20, WATER)

# ── Main game ─────────────────────────────────────────────────────────────────
def game(high_score=0):
    wave    = 1
    score   = 0
    carried = 0
    oxy     = 100.0
    was_surfaced  = False
    oxy_warned    = False   # track if we've played the low-oxy warning this dip

    sub_x = W // 2 - SUB_W // 2
    sub_y = PLAY_TOP + 60
    torpedoes  = []
    etorpedoes = []
    enemies    = initial_enemies(wave)
    divers     = initial_divers()
    max_ene    = 3 + wave

    draw_bg()
    draw_hud(score, high_score, wave, carried, oxy)
    draw_sub(sub_x, sub_y)
    for d in divers:
        if d[2]: draw_diver(d[0], d[1])
    for e in enemies:
        if e[3] == 0: draw_fish(e[0], e[1], e[2])
        else:         draw_esub(e[0], e[1])

    last_tick  = time.ticks_ms()
    last_shot  = 0
    spawn_cd   = 0
    hud_dirty  = True

    while True:
        now = time.ticks_ms()
        if time.ticks_diff(now, last_tick) < TICK_MS:
            time.sleep_ms(5)
            continue
        last_tick = now

        held = keys.read()

        # ── Move sub ──────────────────────────────────────────────────────
        erase_sub(sub_x, sub_y)
        if held == LEFT:
            sub_x -= SUB_SPD * 2
        elif held == RIGHT:
            sub_x += SUB_SPD * 2
        if held == UP:
            sub_y -= SUB_SPD * 2
        elif held == DOWN:
            sub_y += SUB_SPD * 2

        sub_x = max(0, min(W - SUB_W, sub_x))
        sub_y = max(HUD_H + 2, min(FLOOR_Y - SUB_H, sub_y))

        # ── Shoot ─────────────────────────────────────────────────────────
        if held == ACTION and time.ticks_diff(now, last_shot) >= SHOT_CD:
            if len(torpedoes) < MAX_TORPS:
                ty = sub_y + SUB_H // 2
                torpedoes.append([sub_x + SUB_W,  ty,  TORP_SPD])
                torpedoes.append([sub_x - TORP_W, ty, -TORP_SPD])
                last_shot = now
                sfx.shoot()

        # ── Oxygen / surfacing ────────────────────────────────────────────
        at_surface = sub_y <= SURF_Y + 2
        if at_surface:
            oxy = min(100.0, oxy + OXY_FILL)
            oxy_warned = False   # reset warning when refilling
            if not was_surfaced:
                was_surfaced = True
                if carried > 0:
                    sfx.surface()
                    score += carried * 50 * wave
                    if score > high_score:
                        high_score = score
                    carried = 0
                    wave += 1
                    max_ene = 3 + wave
                    for e in enemies:
                        if e[3] == 0: erase_fish(e[0], e[1])
                        else:         erase_esub(e[0], e[1])
                    enemies = initial_enemies(wave)
                    for d in divers:
                        if d[2]: erase_diver(d[0], d[1])
                    divers = initial_divers()
                    for d in divers:
                        if d[2]: draw_diver(d[0], d[1])
                    sfx.level_up()
                    show_wave_msg(wave)
            hud_dirty = True
        else:
            was_surfaced = False
            oxy -= OXY_DRAIN + (wave - 1) * OXY_WAVE
            hud_dirty = True
            # Play warning beep once when oxygen drops below threshold
            if oxy <= OXY_WARN and not oxy_warned:
                sfx.oxygen_low()
                oxy_warned = True

        if oxy <= 0:
            erase_sub(sub_x, sub_y)
            sfx.die()
            return score, high_score

        # ── Player torpedoes ──────────────────────────────────────────────
        live_torps = []
        for t in torpedoes:
            erase_torp(t[0], t[1])
            t[0] += t[2]
            if 0 <= t[0] <= W - TORP_W:
                live_torps.append(t)
        torpedoes = live_torps

        # ── Enemy torpedoes ───────────────────────────────────────────────
        live_etorps = []
        for t in etorpedoes:
            erase_etorp(t[0], t[1])
            t[0] += t[2]
            if 0 <= t[0] <= W - ETORP_W:
                live_etorps.append(t)
        etorpedoes = live_etorps

        # ── Move enemies ──────────────────────────────────────────────────
        live_enemies = []
        for e in enemies:
            if e[3] == 0: erase_fish(e[0], e[1])
            else:         erase_esub(e[0], e[1])

            e[0] += e[2]

            if e[3] == 0:
                if e[0] <= 0:
                    e[0] = 0;         e[2] = abs(e[2])
                elif e[0] >= W - FISH_W:
                    e[0] = W - FISH_W; e[2] = -abs(e[2])
                live_enemies.append(e)
            else:
                if -ESUB_W <= e[0] <= W:
                    e[4] -= 1
                    if e[4] <= 0:
                        e[4] = random.randint(35, 75)
                        tdx = ETORP_SPD if sub_x > e[0] else -ETORP_SPD
                        etorpedoes.append([e[0], e[1] + ESUB_H//2, tdx])
                    live_enemies.append(e)
        enemies = live_enemies

        # ── Spawn enemies ─────────────────────────────────────────────────
        spawn_cd -= 1
        if spawn_cd <= 0 and len(enemies) < max_ene:
            spawn_cd = random.randint(15, 50)
            if wave < 3 or random.randint(0, 2) > 0:
                enemies.append(spawn_fish(wave))
            else:
                enemies.append(spawn_esub(wave))

        # ── Torpedo vs enemy ──────────────────────────────────────────────
        t_kill = set()
        e_kill = set()
        for ti, t in enumerate(torpedoes):
            for ei, e in enumerate(enemies):
                ew = FISH_W if e[3] == 0 else ESUB_W
                eh = FISH_H if e[3] == 0 else ESUB_H
                if overlaps(t[0], t[1], TORP_W, TORP_H, e[0], e[1], ew, eh):
                    t_kill.add(ti)
                    e_kill.add(ei)
                    pts = (10 if e[3] == 0 else 25) * wave
                    score += pts
                    if score > high_score:
                        high_score = score
                    sfx.explosion()
                    hud_dirty = True
        torpedoes = [t for i, t in enumerate(torpedoes) if i not in t_kill]
        enemies   = [e for i, e in enumerate(enemies)   if i not in e_kill]

        # ── Enemy torpedo vs player ───────────────────────────────────────
        for t in etorpedoes:
            if overlaps(t[0], t[1], ETORP_W, ETORP_H, sub_x, sub_y+2, SUB_W, SUB_H-2):
                sfx.die()
                return score, high_score

        # ── Player sub vs enemy ───────────────────────────────────────────
        for e in enemies:
            ew = FISH_W if e[3] == 0 else ESUB_W
            eh = FISH_H if e[3] == 0 else ESUB_H
            if overlaps(sub_x+2, sub_y+2, SUB_W-4, SUB_H-4, e[0], e[1], ew, eh):
                sfx.die()
                return score, high_score

        # ── Collect divers ────────────────────────────────────────────────
        for d in divers:
            if d[2] and overlaps(sub_x, sub_y, SUB_W, SUB_H, d[0], d[1], DIV_W, DIV_H):
                d[2] = False
                erase_diver(d[0], d[1])
                if carried < MAX_CARRY:
                    carried += 1
                    score   += 50
                    sfx.rescue()
                    hud_dirty = True

        # Spawn new divers occasionally
        alive = sum(1 for d in divers if d[2])
        if alive < 4 and carried < MAX_CARRY and random.randint(0, 120) == 0:
            x = random.randint(10, W - DIV_W - 10)
            y = random.randint(PLAY_TOP + 30, FLOOR_Y - DIV_H - 15)
            divers.append([x, y, True])
            draw_diver(x, y)

        # ── Draw frame ────────────────────────────────────────────────────
        redraw_surface_line()

        for e in enemies:
            if e[3] == 0: draw_fish(e[0], e[1], e[2])
            else:         draw_esub(e[0], e[1])

        for t in torpedoes:
            draw_torp(t[0], t[1])
        for t in etorpedoes:
            draw_etorp(t[0], t[1])

        for d in divers:
            if d[2]: draw_diver(d[0], d[1])

        draw_sub(sub_x, sub_y)

        if hud_dirty:
            draw_hud(score, high_score, wave, carried, oxy)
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
high = scores.get('SEAQUEST')
while True:
    tft.fill(BLACK)
    tft.text(font, "SEAQUEST",       56,  60, CYAN,   BLACK)
    tft.text(font, "Rescue divers!", 24,  80, WHITE,  BLACK)
    tft.text(font, "Surface to",     24,  96, WHITE,  BLACK)
    tft.text(font, "advance waves",  24, 112, WHITE,  BLACK)
    tft.text(font, "Watch oxygen!",  24, 128, ORANGE, BLACK)
    tft.text(font, "ACTION=fire",    24, 152, GRAY,   BLACK)
    tft.text(font, "ACTION to play", 24, 176, WHITE,  BLACK)
    tft.text(font, "UP     = menu",  24, 192, GRAY,   BLACK)
    tft.text(font, "HI:{:05d}".format(high), 56, 212, YELLOW, BLACK)

    wait_for_action_or_menu()

    score, high = game(high)
    scores.save('SEAQUEST', high)
    sfx.game_over()

    tft.fill_rect(30, 95, 180, 50, BLACK)
    tft.rect(30, 95, 180, 50, GRAY)
    tft.text(font, "  GAME OVER",                            38, 103, RED,    BLACK)
    tft.text(font, "S:{:05d} H:{:05d}".format(score, high), 38, 121, YELLOW, BLACK)
    time.sleep_ms(1200)

    tft.fill_rect(20, 155, 200, 36, BLACK)
    tft.text(font, "ACTION = retry", 28, 159, WHITE, BLACK)
    tft.text(font, "UP     = menu",  28, 175, GRAY,  BLACK)

    wait_for_action_or_menu()
