# Mastermind - PixelVault edition (Pygame)
# Guess the secret row of 4 pegs from 6 colours in 10 attempts.
# Click a palette colour, then click a slot; Enter submits, Backspace undoes.
# R / N: new game | Esc: quit
import random
import sys
from collections import Counter

import pygame

WIDTH, HEIGHT = 640, 480
FPS = 30
SLOTS = 4
MAX_TRIES = 10
COLORS = (
    ("red", (232, 86, 96)),
    ("yellow", (246, 204, 72)),
    ("green", (76, 206, 124)),
    ("blue", (84, 152, 240)),
    ("violet", (178, 110, 238)),
    ("cyan", (70, 210, 214)),
)

ROW_Y0, ROW_H = 92, 28
SLOT_X = (64, 92, 120, 148)
SLOT_R = 10
FB_X = (216, 240)
FB_DY, FB_R = 7, 5
PAL_X0, PAL_GAP, PAL_Y, PAL_R = 76, 70, 404, 16
SUBMIT_RECT = (486, 392, 132, 24)
UNDO_RECT = (486, 422, 132, 24)

BG = (17, 18, 34)
PANEL = (26, 28, 50)
ROW_BG = (34, 38, 68)
TEXT = (238, 240, 255)
MUTED = (152, 158, 196)
GOLD = (246, 202, 90)
GOOD = (72, 210, 150)
BAD = (246, 108, 108)
EMPTY = (56, 62, 96)


# ------------------------------------------------------------------ logic
def score(secret, guess):
    """Number of exact matches and colour-only (partial) matches."""
    exact = sum(a == b for a, b in zip(secret, guess))
    common = sum((Counter(secret) & Counter(guess)).values())
    return exact, common - exact


class Game:
    def __init__(self):
        self.reset()

    def reset(self):
        self.secret = [random.randrange(len(COLORS)) for _ in range(SLOTS)]
        self.guesses = []
        self.current = []
        self.selected = 0
        self.result = None
        self.status = "Выберите цвет, затем нажмите на слот"
        self.feedback = ""

    def choose_color(self, index):
        if 0 <= index < len(COLORS):
            self.selected = index
            self.status = "Выбран цвет %d" % (index + 1)

    def set_slot(self, index):
        if self.result:
            return
        if index > len(self.current):
            self.status = "Заполняйте слоты по порядку"
            return
        if index < len(self.current):
            self.current[index] = self.selected
        else:
            self.current.append(self.selected)
        self.status = "Код: %d из %d фишек" % (len(self.current), SLOTS)

    def undo(self):
        if self.result:
            return
        if self.current:
            self.current.pop()
            self.status = "Последняя фишка убрана"
        else:
            self.status = "Нечего отменять"

    def submit(self):
        if self.result:
            return
        if len(self.current) < SLOTS:
            self.status = "Нужно ровно %d фишки" % SLOTS
            return
        exact, partial = score(self.secret, self.current)
        self.guesses.append({"code": self.current[:], "exact": exact, "partial": partial})
        self.feedback = "%d точно, %d частично" % (exact, partial)
        self.current = []
        if exact == SLOTS:
            self.result = "win"
            self.status = "Секрет угадан!"
        elif len(self.guesses) == MAX_TRIES:
            self.result = "lose"
            self.status = "Попытки закончились"
        else:
            self.status = self.feedback + " | Попытка %d" % (len(self.guesses) + 1)

    def attempt(self):
        return min(len(self.guesses) + 1, MAX_TRIES)


# ---------------------------------------------------------------- drawing
def center_text(screen, font, text, color, cx, cy):
    surf = font.render(text, True, color)
    screen.blit(surf, (cx - surf.get_width() // 2, cy - surf.get_height() // 2))


def draw_peg(screen, color_index, x, y, radius):
    color = COLORS[color_index][1]
    pygame.draw.circle(screen, (10, 12, 24), (x + 1, y + 2), radius + 2)
    pygame.draw.circle(screen, color, (x, y), radius)
    pygame.draw.circle(screen, tuple(min(255, v + 55) for v in color), (x - radius // 3, y - radius // 3), radius // 3)


def draw_row(screen, row, code, exact, partial, active):
    cy = ROW_Y0 + row * ROW_H + ROW_H // 2
    if active:
        pygame.draw.rect(screen, ROW_BG, (44, ROW_Y0 + row * ROW_H, 240, ROW_H), border_radius=5)
    for i, x in enumerate(SLOT_X):
        if i < len(code):
            draw_peg(screen, code[i], x, cy, SLOT_R)
        else:
            pygame.draw.circle(screen, EMPTY, (x, cy), SLOT_R, 2)
    pins = [BAD] * exact + [TEXT] * partial + [EMPTY] * (SLOTS - exact - partial)
    for i, color in enumerate(pins[:SLOTS]):
        x = FB_X[i % 2]
        y = cy + (-FB_DY if i < 2 else FB_DY)
        pygame.draw.circle(screen, (10, 12, 24), (x, y), FB_R + 1)
        pygame.draw.circle(screen, color, (x, y), FB_R)


def in_rect(pos, rect):
    x, y = pos
    return rect[0] <= x <= rect[0] + rect[2] and rect[1] <= y <= rect[1] + rect[3]


def draw(screen, game, fonts, mouse):
    big, mid, small = fonts
    screen.fill(BG)
    center_text(screen, mid, "MASTERMIND", TEXT, WIDTH // 2, 18)
    center_text(screen, small, "Попытка %d / %d" % (game.attempt(), MAX_TRIES), GOLD, WIDTH // 2, 44)
    center_text(screen, small, game.status, TEXT, WIDTH // 2, 68)

    for row in range(MAX_TRIES):
        if row < len(game.guesses):
            g = game.guesses[row]
            draw_row(screen, row, g["code"], g["exact"], g["partial"], False)
        else:
            active = row == len(game.guesses) and not game.result
            draw_row(screen, row, game.current if active else [], 0, 0, active)

    pygame.draw.rect(screen, PANEL, (304, 88, 296, 284), border_radius=10)
    center_text(screen, small, "ПОДСКАЗКИ", TEXT, 452, 110)
    for i, line in enumerate(("Красный PIN = точно", "Белый PIN = частично", "6 цветов, 4 позиции", "10 попыток")):
        center_text(screen, small, line, MUTED, 452, 144 + i * 24)
    pygame.draw.line(screen, (70, 76, 116), (324, 252), (580, 252), 1)
    center_text(screen, small, "Последняя оценка:", MUTED, 452, 276)
    center_text(screen, small, game.feedback or "-", GOLD, 452, 302)
    center_text(screen, small, "Секрет:", MUTED, 452, 332)
    if game.result:
        for i, color_index in enumerate(game.secret):
            draw_peg(screen, color_index, 404 + i * 32, 352, 8)
    else:
        center_text(screen, small, "? ? ? ?", MUTED, 452, 352)

    for i, (name, color) in enumerate(COLORS):
        x = PAL_X0 + i * PAL_GAP
        y = PAL_Y
        if i == game.selected:
            pygame.draw.circle(screen, TEXT, (x, y), PAL_R + 5, 2)
        pygame.draw.circle(screen, (10, 12, 24), (x + 1, y + 2), PAL_R + 2)
        pygame.draw.circle(screen, color, (x, y), PAL_R)
        label = small.render(str(i + 1), True, (20, 20, 30) if i in (1, 2, 5) else TEXT)
        screen.blit(label, (x - label.get_width() // 2, y - label.get_height() // 2))

    for rect, label, color in ((SUBMIT_RECT, "SUBMIT (Enter)", GOOD), (UNDO_RECT, "UNDO (Backspace)", MUTED)):
        hover = in_rect(mouse, rect)
        pygame.draw.rect(screen, (44, 54, 88) if hover else (36, 42, 72), rect, border_radius=6)
        pygame.draw.rect(screen, color, rect, 2, border_radius=6)
        center_text(screen, small, label, TEXT, rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)

    center_text(screen, small, "Click colour + slot    1-6: colour    Enter: submit", TEXT, WIDTH // 2, 452)
    center_text(screen, small, "Backspace: undo    R,N: new game    Esc: quit", MUTED, WIDTH // 2, 470)

    if game.result:
        overlay = pygame.Surface((WIDTH, HEIGHT))
        overlay.set_alpha(195)
        overlay.fill((8, 10, 22))
        screen.blit(overlay, (0, 0))
        pygame.draw.rect(screen, PANEL, (110, 150, 420, 180), border_radius=14)
        pygame.draw.rect(screen, GOOD if game.result == "win" else BAD,
                         (110, 150, 420, 180), 3, border_radius=14)
        title = "Вы угадали код!" if game.result == "win" else "Код не угадан"
        center_text(screen, big, title, GOOD if game.result == "win" else TEXT, WIDTH // 2, 205)
        for i, color_index in enumerate(game.secret):
            draw_peg(screen, color_index, 260 + i * 42, 256, 13)
        center_text(screen, mid, "Press R to play again", TEXT, WIDTH // 2, 298)


def quit_game():
    pygame.quit()
    sys.exit()


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Mastermind - PixelVault")
    clock = pygame.time.Clock()
    fonts = (pygame.font.Font(None, 44), pygame.font.Font(None, 28), pygame.font.Font(None, 19))
    game = Game()
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                quit_game()
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    quit_game()
                elif e.key in (pygame.K_r, pygame.K_n):
                    game.reset()
                elif e.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6):
                    game.choose_color(e.key - pygame.K_1)
                elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    game.submit()
                elif e.key == pygame.K_BACKSPACE:
                    game.undo()
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                x, y = e.pos
                if in_rect((x, y), SUBMIT_RECT):
                    game.submit()
                elif in_rect((x, y), UNDO_RECT):
                    game.undo()
                elif PAL_Y - PAL_R - 6 <= y <= PAL_Y + PAL_R + 6:
                    for i in range(len(COLORS)):
                        if abs(x - (PAL_X0 + i * PAL_GAP)) <= PAL_R + 5:
                            game.choose_color(i)
                            break
                else:
                    row = (y - ROW_Y0) // ROW_H
                    cy = ROW_Y0 + row * ROW_H + ROW_H // 2
                    if row == len(game.guesses) and not game.result and abs(y - cy) <= ROW_H // 2:
                        for i, sx in enumerate(SLOT_X):
                            if abs(x - sx) <= SLOT_R + 4:
                                game.set_slot(i)
                                break
        draw(screen, game, fonts, pygame.mouse.get_pos())
        pygame.display.flip()
        clock.tick(FPS)


if __name__ == "__main__":
    main()
