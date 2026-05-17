# tetris.py — Tetris for Pi Pico + ST7789 240x240 + Keyes_AD_Key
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
GRAY    = st7789.color565( 60,  60,  60)
DGRAY   = st7789.color565( 30,  30,  30)
CYAN    = st7789.color565(  0, 220, 220)
BLUE    = st7789.color565( 30,  80, 200)
ORANGE  = st7789.color565(220, 120,   0)
YELLOW  = st7789.color565(220, 200,   0)
GREEN   = st7789.color565( 50, 180,  50)
PURPLE  = st7789.color565(150,  50, 200)
RED     = st7789.color565(200,  40,  40)

# ── Layout ────────────────────────────────────────────────────────────────────
CELL      = 11
COLS      = 10
ROWS      = 20
BOARD_X   = 12
BOARD_Y   = 20
SCORE_H   = 20
PANEL_X   = BOARD_X + COLS * CELL + 6

# ── Tetrominoes ───────────────────────────────────────────────────────────────
PIECES = [
    [[(0,1),(1,1),(2,1),(3,1)], [(2,0),(2,1),(2,2),(2,3)],
     [(0,2),(1,2),(2,2),(3,2)], [(1,0),(1,1),(1,2),(1,3)]],
    [[(1,0),(2,0),(1,1),(2,1)]]*4,
    [[(0,1),(1,1),(2,1),(1,0)], [(1,0),(1,1),(1,2),(2,1)],
     [(0,1),(1,1),(2,1),(1,2)], [(1,0),(1,1),(1,2),(0,1)]],
    [[(1,0),(2,0),(0,1),(1,1)], [(1,0),(1,1),(2,1),(2,2)],
     [(1,1),(2,1),(0,2),(1,2)], [(0,0),(0,1),(1,1),(1,2)]],
    [[(0,0),(1,0),(1,1),(2,1)], [(2,0),(1,1),(2,1),(1,2)],
     [(0,1),(1,1),(1,2),(2,2)], [(1,0),(0,1),(1,1),(0,2)]],
    [[(0,0),(0,1),(1,1),(2,1)], [(1,0),(2,0),(1,1),(1,2)],
     [(0,1),(1,1),(2,1),(2,2)], [(1,0),(1,1),(0,2),(1,2)]],
    [[(2,0),(0,1),(1,1),(2,1)], [(1,0),(1,1),(1,2),(2,2)],
     [(0,1),(1,1),(2,1),(0,2)], [(0,0),(1,0),(1,1),(1,2)]],
]
COLORS = [CYAN, YELLOW, PURPLE, GREEN, RED, BLUE, ORANGE]

LINE_POINTS = [0, 100, 300, 500, 800]
LEVEL_LINES = 10
TICK_INIT   = 500
TICK_MIN    = 80

keys = Keys()

# ── Board helpers ─────────────────────────────────────────────────────────────
def new_board():
    return [[0] * COLS for _ in range(ROWS)]

def cell_xy(col, row):
    return BOARD_X + col * CELL, BOARD_Y + row * CELL

def draw_cell(col, row, color):
    x, y = cell_xy(col, row)
    if color == BLACK:
        tft.fill_rect(x, y, CELL, CELL, BLACK)
        tft.rect(x, y, CELL, CELL, DGRAY)
    else:
        tft.fill_rect(x + 1, y + 1, CELL - 2, CELL - 2, color)
        tft.rect(x, y, CELL, CELL, BLACK)

def draw_row(board, r):
    for c in range(COLS):
        draw_cell(c, r, COLORS[board[r][c] - 1] if board[r][c] else BLACK)

def draw_rows(board, row_set):
    for r in row_set:
        if 0 <= r < ROWS:
            draw_row(board, r)

def draw_board(board):
    for r in range(ROWS):
        draw_row(board, r)

def draw_border():
    tft.rect(BOARD_X - 1, BOARD_Y - 1, COLS * CELL + 2, ROWS * CELL + 2, GRAY)

def draw_panel(score, high, level, lines, np, nr):
    px = PANEL_X
    tft.fill_rect(px, BOARD_Y, 240 - px, ROWS * CELL, BLACK)
    tft.text(font, "NEXT", px, BOARD_Y,       GRAY,   BLACK)
    tft.text(font, "SCR",  px, BOARD_Y + 52,  GRAY,   BLACK)
    tft.text(font, "{:05d}".format(score),  px, BOARD_Y + 64,  WHITE,  BLACK)
    tft.text(font, "HI",   px, BOARD_Y + 90,  GRAY,   BLACK)
    tft.text(font, "{:05d}".format(high),   px, BOARD_Y + 102, YELLOW, BLACK)
    tft.text(font, "LVL",  px, BOARD_Y + 128, GRAY,   BLACK)
    tft.text(font, "{:02d}".format(level),  px, BOARD_Y + 140, WHITE,  BLACK)
    tft.text(font, "LNS",  px, BOARD_Y + 166, GRAY,   BLACK)
    tft.text(font, "{:03d}".format(lines),  px, BOARD_Y + 178, WHITE,  BLACK)
    for dr in range(4):
        for dc in range(4):
            px2 = PANEL_X + dc * 9
            py2 = BOARD_Y + 16 + dr * 9
            if (dc, dr) in PIECES[np][nr]:
                tft.fill_rect(px2, py2, 8, 8, COLORS[np])
            else:
                tft.fill_rect(px2, py2, 8, 8, BLACK)

def draw_score_bar():
    tft.fill_rect(0, 0, 240, SCORE_H, BLACK)
    tft.text(font, "TETRIS", 2, 2, CYAN, BLACK)

def piece_cells(piece, rot, col, row):
    return [(col + dc, row + dr) for dc, dr in PIECES[piece][rot]]

def piece_rows(piece, rot, row):
    return set(row + dr for dc, dr in PIECES[piece][rot])

def valid(board, piece, rot, col, row):
    for c, r in piece_cells(piece, rot, col, row):
        if c < 0 or c >= COLS or r >= ROWS: return False
        if r >= 0 and board[r][c]:          return False
    return True

def lock(board, piece, rot, col, row):
    for c, r in piece_cells(piece, rot, col, row):
        if r >= 0: board[r][c] = piece + 1

def clear_lines(board):
    full = [r for r in range(ROWS) if all(board[r])]
    for r in full:
        del board[r]
        board.insert(0, [0] * COLS)
    return len(full)

def draw_piece(piece, rot, col, row, color=None):
    c = color if color else COLORS[piece]
    for pc, pr in piece_cells(piece, rot, col, row):
        if pr >= 0: draw_cell(pc, pr, c)

def ghost_row(board, piece, rot, col, row):
    gr = row
    while valid(board, piece, rot, col, gr + 1):
        gr += 1
    return gr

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

# ── Main game ─────────────────────────────────────────────────────────────────
def game(high_score=0):
    board = new_board()
    tft.fill(BLACK)
    draw_score_bar()
    draw_border()
    draw_board(board)

    score = 0
    level = 0
    lines = 0

    cur_piece = random.randint(0, 6)
    cur_rot   = 0
    cur_col   = COLS // 2 - 2
    cur_row   = 0
    nxt_piece = random.randint(0, 6)
    nxt_rot   = 0

    draw_panel(score, high_score, level, lines, nxt_piece, nxt_rot)
    draw_piece(cur_piece, cur_rot, cur_col, cur_row)

    last_drop      = time.ticks_ms()
    last_input     = time.ticks_ms()
    INPUT_COOLDOWN = 120

    while True:
        now = time.ticks_ms()

        # ── Input — only sample button when cooldown has elapsed ──────────
        # Calling keys.pressed() outside the cooldown block consumes the
        # press event and throws it away, causing missed/glitchy inputs.
        if time.ticks_diff(now, last_input) >= INPUT_COOLDOWN:
            btn = keys.pressed()

            if btn == LEFT and valid(board, cur_piece, cur_rot, cur_col - 1, cur_row):
                draw_rows(board, piece_rows(cur_piece, cur_rot, cur_row))
                cur_col -= 1
                draw_piece(cur_piece, cur_rot, cur_col, cur_row)
                sfx.bounce()
                last_input = now

            elif btn == RIGHT and valid(board, cur_piece, cur_rot, cur_col + 1, cur_row):
                draw_rows(board, piece_rows(cur_piece, cur_rot, cur_row))
                cur_col += 1
                draw_piece(cur_piece, cur_rot, cur_col, cur_row)
                sfx.bounce()
                last_input = now

            elif btn == DOWN:
                if valid(board, cur_piece, cur_rot, cur_col, cur_row + 1):
                    draw_rows(board, piece_rows(cur_piece, cur_rot, cur_row))
                    cur_row  += 1
                    draw_piece(cur_piece, cur_rot, cur_col, cur_row)
                    last_drop = now
                last_input = now

            elif btn == UP:
                old_rows = piece_rows(cur_piece, cur_rot, cur_row)
                new_row  = ghost_row(board, cur_piece, cur_rot, cur_col, cur_row)
                draw_rows(board, old_rows | set(range(cur_row, new_row + 1)))
                cur_row   = new_row
                draw_piece(cur_piece, cur_rot, cur_col, cur_row)
                sfx.shoot()
                last_drop  = 0
                last_input = now

            elif btn == ACTION:
                new_rot = (cur_rot + 1) % 4
                for kick in [0, 1, -1, 2, -2]:
                    if valid(board, cur_piece, new_rot, cur_col + kick, cur_row):
                        old_rows = piece_rows(cur_piece, cur_rot, cur_row)
                        cur_rot  = new_rot
                        cur_col += kick
                        draw_rows(board, old_rows | piece_rows(cur_piece, cur_rot, cur_row))
                        draw_piece(cur_piece, cur_rot, cur_col, cur_row)
                        sfx.bounce()
                        break
                last_input = now

        # ── Gravity ───────────────────────────────────────────────────────
        if time.ticks_diff(now, last_drop) >= max(TICK_MIN, TICK_INIT - level * 40):
            last_drop = now
            if valid(board, cur_piece, cur_rot, cur_col, cur_row + 1):
                draw_rows(board, piece_rows(cur_piece, cur_rot, cur_row))
                cur_row += 1
                draw_piece(cur_piece, cur_rot, cur_col, cur_row)
            else:
                lock(board, cur_piece, cur_rot, cur_col, cur_row)
                cleared = clear_lines(board)
                if cleared:
                    score += LINE_POINTS[cleared] * (level + 1)
                    lines += cleared
                    old_level = level
                    level = lines // LEVEL_LINES
                    if score > high_score:
                        high_score = score
                    if level > old_level:
                        sfx.level_up()
                    else:
                        sfx.score()
                else:
                    sfx.bounce()
                draw_board(board)
                draw_border()

                cur_piece = nxt_piece
                cur_rot   = nxt_rot
                cur_col   = COLS // 2 - 2
                cur_row   = 0
                nxt_piece = random.randint(0, 6)
                nxt_rot   = 0

                draw_panel(score, high_score, level, lines, nxt_piece, nxt_rot)

                if not valid(board, cur_piece, cur_rot, cur_col, cur_row):
                    sfx.game_over()
                    return score, high_score

                draw_piece(cur_piece, cur_rot, cur_col, cur_row)

# ── Entry point ───────────────────────────────────────────────────────────────
high = scores.get('TETRIS')
while True:
    tft.fill(BLACK)
    tft.text(font, " TETRIS",        55,  75, CYAN,   BLACK)
    tft.text(font, "ACTION=rotate",  20, 100, WHITE,  BLACK)
    tft.text(font, "UP=hard drop",   20, 116, WHITE,  BLACK)
    tft.text(font, "ACTION to play", 20, 140, WHITE,  BLACK)
    tft.text(font, "UP     = menu",  20, 156, GRAY,   BLACK)
    tft.text(font, "HI:{:05d}".format(high), 40, 178, YELLOW, BLACK)

    wait_for_action_or_menu()

    score, high = game(high)
    scores.save('TETRIS', high)

    tft.fill_rect(30, 88, 180, 64, BLACK)
    tft.rect(30, 88, 180, 64, GRAY)
    tft.text(font, "  GAME OVER",                            38,  96, RED,    BLACK)
    tft.text(font, "S:{:05d} H:{:05d}".format(score, high), 38, 114, YELLOW, BLACK)
    tft.text(font, "ACTION = retry",                         38, 132, WHITE,  BLACK)
    tft.text(font, "UP     = menu",                          38, 148, GRAY,   BLACK)
    time.sleep_ms(1000)

    wait_for_action_or_menu()
