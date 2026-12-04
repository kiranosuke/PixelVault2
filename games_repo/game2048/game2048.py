# 2048 - PixelVault edition (Pygame)
# Arrows / WASD: slide tiles | R: restart | Esc: quit
import random
import sys

import pygame

SIZE = 4
WIDTH, HEIGHT = 640, 480
FPS = 30
TILE, GAP = 88, 10
BOARD = SIZE * TILE + (SIZE + 1) * GAP
BX, BY = 24, (HEIGHT - BOARD) // 2

BG = (18, 20, 34)
PANEL = (28, 32, 56)
EMPTY = (40, 44, 78)
TEXT = (235, 238, 255)
MUTED = (150, 156, 195)
DARK = (30, 28, 50)
TILE_COLORS = {
    2: (96, 110, 190), 4: (84, 140, 210), 8: (60, 170, 200), 16: (52, 190, 160),
    32: (110, 200, 110), 64: (190, 200, 80), 128: (240, 190, 70), 256: (245, 150, 60),
    512: (245, 110, 80), 1024: (240, 80, 130), 2048: (170, 90, 255),
}


# ------------------------------------------------------------------ logic
def slide_left(row):
    """Slides and merges one row to the left. Returns (new_row, points)."""
    tiles = [v for v in row if v]
    out, points, i = [], 0, 0
    while i < len(tiles):
        if i + 1 < len(tiles) and tiles[i] == tiles[i + 1]:
            out.append(tiles[i] * 2)
            points += tiles[i] * 2
            i += 2
        else:
            out.append(tiles[i])
            i += 1
    out += [0] * (len(row) - len(out))
    return out, points


def move(board, direction):
    """direction: 'left' | 'right' | 'up' | 'down'. Returns (board, points, moved)."""
    b = [r[:] for r in board]
    if direction in ("up", "down"):
        b = [list(col) for col in zip(*b)]
    if direction in ("right", "down"):
        b = [r[::-1] for r in b]
    points, new = 0, []
    for r in b:
        nr, p = slide_left(r)
        new.append(nr)
        points += p
    if direction in ("right", "down"):
        new = [r[::-1] for r in new]
    if direction in ("up", "down"):
        new = [list(col) for col in zip(*new)]
    return new, points, new != board


def add_tile(board):
    empty = [(r, c) for r in range(SIZE) for c in range(SIZE) if board[r][c] == 0]
    if empty:
        r, c = random.choice(empty)
        board[r][c] = 4 if random.random() < 0.1 else 2


def can_move(board):
    for r in range(SIZE):
        for c in range(SIZE):
            if board[r][c] == 0:
                return True
            if c + 1 < SIZE and board[r][c] == board[r][c + 1]:
                return True
            if r + 1 < SIZE and board[r][c] == board[r + 1][c]:
                return True
    return False


class Game2048:
    def __init__(self):
        self.best = 0
        self.reset()

    def reset(self):
        self.board = [[0] * SIZE for _ in range(SIZE)]
        self.score = 0
        self.won = False        # 2048 was reached at least once
        self.won_msg = False    # show the "You made 2048" banner until the next move
        self.over = False
        add_tile(self.board)
        add_tile(self.board)

    def play(self, direction):
        if self.over:
            return
        new, points, moved = move(self.board, direction)
        if not moved:
            return
        self.board = new
        self.won_msg = False
        self.score += points
        self.best = max(self.best, self.score)
        add_tile(self.board)
        if not self.won and any(v >= 2048 for row in self.board for v in row):
            self.won = True
            self.won_msg = True
        if not can_move(self.board):
            self.over = True


# ---------------------------------------------------------------- drawing
def center_text(screen, font, text, color, cx, cy):
    surf = font.render(text, True, color)
    screen.blit(surf, (cx - surf.get_width() // 2, cy - surf.get_height() // 2))


def draw(screen, game, fonts):
    big, mid, small = fonts
    screen.fill(BG)
    pygame.draw.rect(screen, PANEL, (BX, BY, BOARD, BOARD), border_radius=12)
    for r in range(SIZE):
        for c in range(SIZE):
            x = BX + GAP + c * (TILE + GAP)
            y = BY + GAP + r * (TILE + GAP)
            v = game.board[r][c]
            color = TILE_COLORS.get(v, (200, 80, 255)) if v else EMPTY
            pygame.draw.rect(screen, color, (x, y, TILE, TILE), border_radius=8)
            if v:
                font = big if v < 1000 else mid
                center_text(screen, font, str(v), TEXT if v >= 8 else DARK, x + TILE // 2, y + TILE // 2)

    px = BX + BOARD + 24
    center_text(screen, big, "2048", TEXT, px + 72, 50)
    for i, (label, value) in enumerate((("SCORE", game.score), ("BEST", game.best))):
        y = 100 + i * 78
        pygame.draw.rect(screen, PANEL, (px, y, 144, 62), border_radius=8)
        center_text(screen, small, label, MUTED, px + 72, y + 17)
        center_text(screen, mid, str(value), TEXT, px + 72, y + 42)
    for i, line in enumerate(["Arrows / WASD", "R: restart", "Esc: exit"]):
        center_text(screen, small, line, MUTED, px + 72, 290 + i * 26)

    if game.over or game.won_msg:
        overlay = pygame.Surface((BOARD, BOARD))
        overlay.set_alpha(170)
        overlay.fill((10, 10, 24))
        screen.blit(overlay, (BX, BY))
        msg = "Game over" if game.over else "You made 2048!"
        center_text(screen, big, msg, TEXT, BX + BOARD // 2, BY + BOARD // 2 - 12)
        sub = "Press R to try again" if game.over else "Keep going or press R"
        center_text(screen, small, sub, MUTED, BX + BOARD // 2, BY + BOARD // 2 + 28)


def quit_game():
    pygame.quit()
    sys.exit()


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("2048 - PixelVault")
    clock = pygame.time.Clock()
    fonts = (pygame.font.Font(None, 48), pygame.font.Font(None, 34), pygame.font.Font(None, 24))
    game = Game2048()
    keymap = {
        pygame.K_LEFT: "left", pygame.K_a: "left",
        pygame.K_RIGHT: "right", pygame.K_d: "right",
        pygame.K_UP: "up", pygame.K_w: "up",
        pygame.K_DOWN: "down", pygame.K_s: "down",
    }
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                quit_game()
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    quit_game()
                elif e.key == pygame.K_r:
                    game.reset()
                elif e.key in keymap:
                    game.play(keymap[e.key])
        draw(screen, game, fonts)
        pygame.display.flip()
        clock.tick(FPS)


if __name__ == "__main__":
    main()
