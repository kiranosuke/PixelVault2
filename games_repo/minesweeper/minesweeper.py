# Minesweeper - PixelVault edition (Pygame)
# Left click: open a cell (click on a number with enough flags opens its neighbours)
# Right click: flag | R or click the smiley: new game | Esc: quit
import random
import sys
import time

import pygame

COLS, ROWS, CELL = 20, 13, 32
MINES = 35
TOP = 64
WIDTH, HEIGHT = COLS * CELL, TOP + ROWS * CELL      # 640 x 480
FPS = 30

BG = (18, 20, 34)
PANEL = (28, 32, 56)
CLOSED = (66, 74, 140)
CLOSED_EDGE = (96, 106, 178)
OPENED = (24, 27, 48)
TEXT = (235, 238, 255)
MUTED = (150, 156, 195)
RED = (255, 90, 120)
GOOD = (52, 211, 153)
NUM_COLORS = {
    1: (110, 190, 255), 2: (80, 210, 140), 3: (255, 120, 140), 4: (170, 140, 255),
    5: (255, 170, 80), 6: (80, 220, 220), 7: (235, 238, 255), 8: (150, 156, 195),
}


# ------------------------------------------------------------------ logic
class Board:
    def __init__(self, cols=COLS, rows=ROWS, mines=MINES):
        self.cols, self.rows, self.mines = cols, rows, mines
        self.reset()

    def reset(self):
        grid = lambda v: [[v] * self.cols for _ in range(self.rows)]
        self.mine, self.count = grid(False), grid(0)
        self.open, self.flag = grid(False), grid(False)
        self.placed = False
        self.state = "play"          # "play" | "win" | "lose"
        self.start = self.end = None

    def neighbors(self, r, c):
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                rr, cc = r + dr, c + dc
                if (dr or dc) and 0 <= rr < self.rows and 0 <= cc < self.cols:
                    yield rr, cc

    def place_mines(self, fr, fc):
        """Mines are placed after the first click, so it is always safe."""
        banned = {(fr, fc), *self.neighbors(fr, fc)}
        cells = [(r, c) for r in range(self.rows) for c in range(self.cols) if (r, c) not in banned]
        for r, c in random.sample(cells, self.mines):
            self.mine[r][c] = True
        for r in range(self.rows):
            for c in range(self.cols):
                self.count[r][c] = sum(self.mine[a][b] for a, b in self.neighbors(r, c))
        self.placed = True
        self.start = time.time()

    def flags_around(self, r, c):
        return sum(self.flag[a][b] for a, b in self.neighbors(r, c))

    def reveal(self, r, c):
        if self.state != "play" or self.flag[r][c]:
            return
        if self.open[r][c]:                      # chord on an opened number
            if self.count[r][c] and self.flags_around(r, c) == self.count[r][c]:
                for a, b in list(self.neighbors(r, c)):
                    if not self.open[a][b] and not self.flag[a][b]:
                        self._open_cell(a, b)
            self._check_win()
            return
        if not self.placed:
            self.place_mines(r, c)
        self._open_cell(r, c)
        self._check_win()

    def _open_cell(self, r, c):
        if self.mine[r][c]:
            self.open[r][c] = True
            self.state = "lose"
            self.end = time.time()
            return
        stack = [(r, c)]
        while stack:
            cr, cc = stack.pop()
            if self.open[cr][cc] or self.flag[cr][cc]:
                continue
            self.open[cr][cc] = True
            if self.count[cr][cc] == 0:
                stack.extend(n for n in self.neighbors(cr, cc) if not self.open[n[0]][n[1]])

    def toggle_flag(self, r, c):
        if self.state == "play" and not self.open[r][c]:
            self.flag[r][c] = not self.flag[r][c]

    def _check_win(self):
        if self.state != "play":
            return
        for r in range(self.rows):
            for c in range(self.cols):
                if not self.mine[r][c] and not self.open[r][c]:
                    return
        self.state = "win"
        self.end = time.time()

    def flags_used(self):
        return sum(sum(row) for row in self.flag)

    def elapsed(self):
        if self.start is None:
            return 0
        return int((self.end or time.time()) - self.start)


# ---------------------------------------------------------------- drawing
def center_text(screen, font, text, color, cx, cy):
    surf = font.render(text, True, color)
    screen.blit(surf, (cx - surf.get_width() // 2, cy - surf.get_height() // 2))


def draw_cell(screen, board, r, c, font):
    x, y = c * CELL, TOP + r * CELL
    cx, cy = x + CELL // 2, y + CELL // 2
    show_mines = board.state != "play"
    if board.open[r][c]:
        pygame.draw.rect(screen, OPENED, (x, y, CELL, CELL))
        if board.mine[r][c]:
            pygame.draw.rect(screen, RED, (x, y, CELL, CELL))
            pygame.draw.circle(screen, (20, 20, 30), (cx, cy), 8)
        elif board.count[r][c]:
            n = board.count[r][c]
            center_text(screen, font, str(n), NUM_COLORS[n], cx, cy)
    else:
        if board.state == "lose" and board.mine[r][c] and not board.flag[r][c]:
            pygame.draw.rect(screen, OPENED, (x, y, CELL, CELL))
            pygame.draw.circle(screen, (20, 20, 30), (cx, cy), 8)
            pygame.draw.circle(screen, RED, (cx, cy), 8, 2)
        else:
            pygame.draw.rect(screen, CLOSED, (x + 1, y + 1, CELL - 2, CELL - 2), border_radius=4)
            pygame.draw.rect(screen, CLOSED_EDGE, (x + 1, y + 1, CELL - 2, CELL - 2), 1, border_radius=4)
        if board.flag[r][c] or (show_mines and board.state == "win" and board.mine[r][c]):
            pygame.draw.line(screen, TEXT, (cx - 3, cy - 9), (cx - 3, cy + 9), 2)
            pygame.draw.polygon(screen, RED, [(cx - 3, cy - 9), (cx + 9, cy - 4), (cx - 3, cy + 1)])
            if board.state == "lose" and not board.mine[r][c]:
                pygame.draw.line(screen, TEXT, (x + 6, y + 6), (x + CELL - 6, y + CELL - 6), 2)
                pygame.draw.line(screen, TEXT, (x + CELL - 6, y + 6), (x + 6, y + CELL - 6), 2)
    pygame.draw.rect(screen, BG, (x, y, CELL, CELL), 1)


def draw(screen, board, fonts):
    big, small = fonts
    screen.fill(BG)
    pygame.draw.rect(screen, PANEL, (0, 0, WIDTH, TOP))
    center_text(screen, big, "%02d" % max(0, board.mines - board.flags_used()), RED, 70, TOP // 2)
    center_text(screen, small, "MINES", MUTED, 70, 14)
    t = min(board.elapsed(), 999)
    center_text(screen, big, "%03d" % t, TEXT, WIDTH - 70, TOP // 2)
    center_text(screen, small, "TIME", MUTED, WIDTH - 70, 14)

    face = {"play": ":)", "win": "B)", "lose": "X("}[board.state]
    pygame.draw.rect(screen, CLOSED, (WIDTH // 2 - 28, 10, 56, 44), border_radius=8)
    center_text(screen, big, face, TEXT, WIDTH // 2, TOP // 2)

    for r in range(board.rows):
        for c in range(board.cols):
            draw_cell(screen, board, r, c, big)

    if board.state != "play":
        msg = "You win!  R: new game" if board.state == "win" else "Boom!  R: new game"
        center_text(screen, small, msg, GOOD if board.state == "win" else RED, WIDTH // 2 + 110, TOP // 2)


def quit_game():
    pygame.quit()
    sys.exit()


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Minesweeper - PixelVault")
    clock = pygame.time.Clock()
    fonts = (pygame.font.Font(None, 36), pygame.font.Font(None, 22))
    board = Board()
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                quit_game()
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    quit_game()
                elif e.key == pygame.K_r:
                    board.reset()
            elif e.type == pygame.MOUSEBUTTONDOWN:
                x, y = e.pos
                if y < TOP:
                    if e.button == 1 and abs(x - WIDTH // 2) <= 28:
                        board.reset()
                    continue
                r, c = (y - TOP) // CELL, x // CELL
                if e.button == 1:
                    board.reveal(r, c)
                elif e.button == 3:
                    board.toggle_flag(r, c)
        draw(screen, board, fonts)
        pygame.display.flip()
        clock.tick(FPS)


if __name__ == "__main__":
    main()
