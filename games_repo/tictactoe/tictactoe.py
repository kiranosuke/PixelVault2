# Tic-Tac-Toe - PixelVault edition (Pygame)
# You play X and go first. Click a cell to move.
# 1 / 2 / 3: difficulty (Easy / Medium / Hard) | R: new round | Esc: quit
import random
import sys

import pygame

WIDTH, HEIGHT = 640, 480
FPS = 30
CELL = 120
BX, BY = 40, 60
BOARD = CELL * 3

BG = (18, 20, 34)
PANEL = (28, 32, 56)
LINE = (90, 98, 160)
TEXT = (235, 238, 255)
MUTED = (150, 156, 195)
X_COLOR = (110, 200, 255)
O_COLOR = (255, 120, 160)
GOOD = (52, 211, 153)
HOVER = (36, 40, 74)

LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]
LEVELS = {1: ("Easy", 0.0), 2: ("Medium", 0.7), 3: ("Hard", 1.0)}   # chance of a perfect move


# ------------------------------------------------------------------ logic
def winner(b):
    """'X', 'O', 'draw' or None (game continues)."""
    for a, c, d in LINES:
        if b[a] != " " and b[a] == b[c] == b[d]:
            return b[a]
    return None if " " in b else "draw"


def win_line(b):
    for a, c, d in LINES:
        if b[a] != " " and b[a] == b[c] == b[d]:
            return (a, c, d)
    return None


def minimax(b, turn):
    """Score from O's point of view: +1 O wins, -1 X wins, 0 draw."""
    w = winner(b)
    if w == "O":
        return 1
    if w == "X":
        return -1
    if w == "draw":
        return 0
    scores = []
    for i in range(9):
        if b[i] == " ":
            b[i] = turn
            scores.append(minimax(b, "X" if turn == "O" else "O"))
            b[i] = " "
    return max(scores) if turn == "O" else min(scores)


def best_move(b):
    best, moves = -2, []
    for i in range(9):
        if b[i] == " ":
            b[i] = "O"
            s = minimax(b, "X")
            b[i] = " "
            if s > best:
                best, moves = s, [i]
            elif s == best:
                moves.append(i)
    return random.choice(moves)


def ai_move(b, level):
    free = [i for i in range(9) if b[i] == " "]
    if random.random() < LEVELS[level][1]:
        return best_move(b)
    return random.choice(free)


class Game:
    def __init__(self):
        self.level = 2
        self.score = {"X": 0, "O": 0, "draw": 0}
        self.new_round()

    def new_round(self):
        self.board = [" "] * 9
        self.result = None
        self.ai_due = None

    def human(self, i, now):
        if self.result or self.ai_due is not None or self.board[i] != " ":
            return
        self.board[i] = "X"
        self._finish()
        if not self.result:
            self.ai_due = now + 400      # small "thinking" pause

    def ai_turn(self, now):
        if self.ai_due is not None and now >= self.ai_due and not self.result:
            self.board[ai_move(self.board, self.level)] = "O"
            self.ai_due = None
            self._finish()

    def _finish(self):
        self.result = winner(self.board)
        if self.result:
            self.score[self.result] += 1


# ---------------------------------------------------------------- drawing
def center_text(screen, font, text, color, cx, cy):
    surf = font.render(text, True, color)
    screen.blit(surf, (cx - surf.get_width() // 2, cy - surf.get_height() // 2))


def cell_center(i):
    return BX + (i % 3) * CELL + CELL // 2, BY + (i // 3) * CELL + CELL // 2


def draw(screen, game, fonts, mouse):
    big, mid, small = fonts
    screen.fill(BG)
    pygame.draw.rect(screen, PANEL, (BX - 12, BY - 12, BOARD + 24, BOARD + 24), border_radius=14)
    mx, my = mouse
    for i in range(9):
        cx, cy = cell_center(i)
        if game.board[i] == " " and not game.result and BX <= mx < BX + BOARD and BY <= my < BY + BOARD \
                and (my - BY) // CELL * 3 + (mx - BX) // CELL == i:
            pygame.draw.rect(screen, HOVER, (cx - CELL // 2 + 4, cy - CELL // 2 + 4, CELL - 8, CELL - 8), border_radius=10)
    for k in (1, 2):
        pygame.draw.line(screen, LINE, (BX + k * CELL, BY + 8), (BX + k * CELL, BY + BOARD - 8), 4)
        pygame.draw.line(screen, LINE, (BX + 8, BY + k * CELL), (BX + BOARD - 8, BY + k * CELL), 4)
    for i, v in enumerate(game.board):
        cx, cy = cell_center(i)
        if v == "X":
            pygame.draw.line(screen, X_COLOR, (cx - 32, cy - 32), (cx + 32, cy + 32), 10)
            pygame.draw.line(screen, X_COLOR, (cx - 32, cy + 32), (cx + 32, cy - 32), 10)
        elif v == "O":
            pygame.draw.circle(screen, O_COLOR, (cx, cy), 36, 9)
    line = win_line(game.board)
    if line:
        pygame.draw.line(screen, GOOD, cell_center(line[0]), cell_center(line[2]), 8)

    px = BX + BOARD + 50
    center_text(screen, mid, "TIC-TAC-TOE", TEXT, px + 70, 64)
    center_text(screen, small, "Level: " + LEVELS[game.level][0], MUTED, px + 70, 104)
    for i, (label, key, color) in enumerate((("You (X)", "X", X_COLOR), ("AI (O)", "O", O_COLOR), ("Draws", "draw", MUTED))):
        y = 150 + i * 40
        center_text(screen, small, label, color, px + 30, y)
        center_text(screen, mid, str(game.score[key]), TEXT, px + 125, y)
    if game.result:
        msg = {"X": "You win!", "O": "AI wins", "draw": "Draw"}[game.result]
        center_text(screen, mid, msg, GOOD if game.result == "X" else TEXT, px + 70, 300)
        center_text(screen, small, "R: next round", MUTED, px + 70, 332)
    else:
        center_text(screen, small, "Your move", MUTED, px + 70, 310)
    center_text(screen, small, "1 Easy  2 Medium  3 Hard", MUTED, px + 70, 400)
    center_text(screen, small, "Esc: exit", MUTED, px + 70, 426)


def quit_game():
    pygame.quit()
    sys.exit()


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Tic-Tac-Toe - PixelVault")
    clock = pygame.time.Clock()
    fonts = (pygame.font.Font(None, 64), pygame.font.Font(None, 34), pygame.font.Font(None, 24))
    game = Game()
    while True:
        now = pygame.time.get_ticks()
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                quit_game()
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    quit_game()
                elif e.key == pygame.K_r:
                    game.new_round()
                elif e.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                    game.level = {pygame.K_1: 1, pygame.K_2: 2, pygame.K_3: 3}[e.key]
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                x, y = e.pos
                if BX <= x < BX + BOARD and BY <= y < BY + BOARD:
                    game.human((y - BY) // CELL * 3 + (x - BX) // CELL, now)
        game.ai_turn(now)
        draw(screen, game, fonts, pygame.mouse.get_pos())
        pygame.display.flip()
        clock.tick(FPS)


if __name__ == "__main__":
    main()
