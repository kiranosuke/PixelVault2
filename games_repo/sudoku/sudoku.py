# Sudoku - PixelVault edition (Pygame)
# Mouse: choose a cell | 1-9: put a digit | 0/Backspace: erase
# Arrows: move | H: hint | N: new puzzle | Esc: quit
import random
import sys
import time

import pygame

WIDTH, HEIGHT = 640, 480
FPS = 30
CELL = 48
GX, GY = 24, 24          # top-left corner of the grid
GRID = CELL * 9
REMOVED = 42             # how many cells are blanked (about 39 givens)

BG = (18, 20, 34)
PANEL = (28, 32, 56)
LINE_THIN = (58, 64, 108)
LINE_BOLD = (150, 156, 215)
TEXT = (235, 238, 255)
MUTED = (150, 156, 195)
USER = (110, 200, 255)
WRONG = (255, 90, 120)
SELECT = (74, 62, 160)
HILITE = (30, 34, 66)
SAME = (48, 56, 110)
GOOD = (52, 211, 153)


# ------------------------------------------------------------------ logic
def candidates(grid, r, c):
    used = set(grid[r]) | {grid[i][c] for i in range(9)}
    br, bc = 3 * (r // 3), 3 * (c // 3)
    for i in range(br, br + 3):
        for j in range(bc, bc + 3):
            used.add(grid[i][j])
    return [d for d in range(1, 10) if d not in used]


def count_solutions(grid, limit=2):
    """Number of solutions, stops counting at `limit` (grid is restored)."""
    best = None
    for r in range(9):
        for c in range(9):
            if grid[r][c] == 0:
                cand = candidates(grid, r, c)
                if not cand:
                    return 0
                if best is None or len(cand) < len(best[2]):
                    best = (r, c, cand)
    if best is None:
        return 1
    r, c, cand = best
    total = 0
    for d in cand:
        grid[r][c] = d
        total += count_solutions(grid, limit - total)
        grid[r][c] = 0
        if total >= limit:
            break
    return total


def fill_grid(grid):
    for r in range(9):
        for c in range(9):
            if grid[r][c] == 0:
                cand = candidates(grid, r, c)
                random.shuffle(cand)
                for d in cand:
                    grid[r][c] = d
                    if fill_grid(grid):
                        return True
                grid[r][c] = 0
                return False
    return True


def generate(removed=REMOVED):
    """Returns (puzzle, solution). The puzzle always has exactly one solution."""
    solution = [[0] * 9 for _ in range(9)]
    fill_grid(solution)
    puzzle = [row[:] for row in solution]
    cells = [(r, c) for r in range(9) for c in range(9)]
    random.shuffle(cells)
    done = 0
    for r, c in cells:
        if done >= removed:
            break
        keep = puzzle[r][c]
        puzzle[r][c] = 0
        if count_solutions(puzzle, 2) == 1:
            done += 1
        else:
            puzzle[r][c] = keep
    return puzzle, solution


def find_conflicts(grid):
    """Cells that share a digit with another cell in the same row/col/box."""
    groups = []
    for i in range(9):
        groups.append([(i, j) for j in range(9)])
        groups.append([(j, i) for j in range(9)])
    for br in range(0, 9, 3):
        for bc in range(0, 9, 3):
            groups.append([(br + i, bc + j) for i in range(3) for j in range(3)])
    bad = set()
    for group in groups:
        seen = {}
        for r, c in group:
            if grid[r][c]:
                seen.setdefault(grid[r][c], []).append((r, c))
        for cells in seen.values():
            if len(cells) > 1:
                bad.update(cells)
    return bad


def is_solved(grid):
    return all(v for row in grid for v in row) and not find_conflicts(grid)


class Sudoku:
    def __init__(self):
        self.new_game()

    def new_game(self):
        self.puzzle, self.solution = generate()
        self.grid = [row[:] for row in self.puzzle]
        self.sel = (4, 4)
        self.start = time.time()
        self.end = None
        self.hints = 0

    def is_given(self, r, c):
        return self.puzzle[r][c] != 0

    def _after_change(self):
        if is_solved(self.grid):
            self.end = time.time()

    def set_value(self, r, c, value):
        if self.end or self.is_given(r, c):
            return
        self.grid[r][c] = value
        self._after_change()

    def hint(self):
        r, c = self.sel
        if self.end or self.is_given(r, c):
            return
        self.grid[r][c] = self.solution[r][c]
        self.hints += 1
        self._after_change()

    def move(self, dr, dc):
        r, c = self.sel
        self.sel = ((r + dr) % 9, (c + dc) % 9)

    def elapsed(self):
        return int((self.end or time.time()) - self.start)


# ---------------------------------------------------------------- drawing
def draw_text(screen, font, text, color, x, y):
    screen.blit(font.render(text, True, color), (x, y))


def draw_center(screen, font, text, color, cx, cy):
    surf = font.render(text, True, color)
    screen.blit(surf, (cx - surf.get_width() // 2, cy - surf.get_height() // 2))


def draw(screen, game, fonts):
    big, mid, small = fonts
    screen.fill(BG)
    sr, sc = game.sel
    sel_val = game.grid[sr][sc]
    bad = find_conflicts(game.grid)

    for r in range(9):
        for c in range(9):
            x, y = GX + c * CELL, GY + r * CELL
            if (r, c) == game.sel:
                color = SELECT
            elif sel_val and game.grid[r][c] == sel_val:
                color = SAME
            elif r == sr or c == sc or (r // 3 == sr // 3 and c // 3 == sc // 3):
                color = HILITE
            else:
                color = PANEL
            pygame.draw.rect(screen, color, (x, y, CELL, CELL))
            v = game.grid[r][c]
            if v:
                if (r, c) in bad:
                    col = WRONG
                elif game.is_given(r, c):
                    col = TEXT
                else:
                    col = USER
                draw_center(screen, big, str(v), col, x + CELL // 2, y + CELL // 2 + 1)

    for i in range(10):
        thick = 3 if i % 3 == 0 else 1
        color = LINE_BOLD if i % 3 == 0 else LINE_THIN
        pygame.draw.line(screen, color, (GX, GY + i * CELL), (GX + GRID, GY + i * CELL), thick)
        pygame.draw.line(screen, color, (GX + i * CELL, GY), (GX + i * CELL, GY + GRID), thick)

    px = GX + GRID + 22
    draw_text(screen, mid, "SUDOKU", TEXT, px, 28)
    t = game.elapsed()
    draw_text(screen, small, "Time   %02d:%02d" % (t // 60, t % 60), MUTED, px, 74)
    draw_text(screen, small, "Hints  %d" % game.hints, MUTED, px, 98)
    draw_text(screen, small, "Errors %d" % len(bad), WRONG if bad else MUTED, px, 122)
    for i, line in enumerate(["Click: select", "1-9: digit", "0: erase", "H: hint", "N: new game", "Esc: exit"]):
        draw_text(screen, small, line, MUTED, px, 190 + i * 24)
    if game.end:
        draw_text(screen, mid, "SOLVED!", GOOD, px, 380)
        draw_text(screen, small, "Press N to play again", MUTED, px, 414)


def quit_game():
    pygame.quit()
    sys.exit()


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Sudoku - PixelVault")
    clock = pygame.time.Clock()
    fonts = (pygame.font.Font(None, 40), pygame.font.Font(None, 40), pygame.font.Font(None, 24))
    game = Sudoku()

    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                quit_game()
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                x, y = e.pos
                if GX <= x < GX + GRID and GY <= y < GY + GRID:
                    game.sel = ((y - GY) // CELL, (x - GX) // CELL)
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    quit_game()
                elif e.key == pygame.K_UP:
                    game.move(-1, 0)
                elif e.key == pygame.K_DOWN:
                    game.move(1, 0)
                elif e.key == pygame.K_LEFT:
                    game.move(0, -1)
                elif e.key == pygame.K_RIGHT:
                    game.move(0, 1)
                elif e.key == pygame.K_n:
                    game.new_game()
                elif e.key == pygame.K_h:
                    game.hint()
                elif e.key in (pygame.K_BACKSPACE, pygame.K_DELETE) or e.unicode == "0":
                    game.set_value(game.sel[0], game.sel[1], 0)
                elif e.unicode and e.unicode in "123456789":
                    game.set_value(game.sel[0], game.sel[1], int(e.unicode))
        draw(screen, game, fonts)
        pygame.display.flip()
        clock.tick(FPS)


if __name__ == "__main__":
    main()
