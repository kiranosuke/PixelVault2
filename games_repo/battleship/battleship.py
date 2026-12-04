# Battleship - PixelVault edition (Pygame)
# Place the fleet with clicks (Space / right click rotates, P places randomly),
# then take turns firing at the computer's hidden fleet.
# R / N: new game | Esc: quit
import random
import sys

import pygame

WIDTH, HEIGHT = 640, 480
FPS = 30
SIZE = 10
CELL = 22
GRID = SIZE * CELL
LX, RX, GY = 42, 378, 104
SHIPS = (5, 4, 3, 3, 2)
DIRECTIONS = ((-1, 0), (1, 0), (0, -1), (0, 1))

BG = (14, 20, 34)
PANEL = (24, 32, 54)
WATER = (30, 62, 104)
WATER_ALT = (26, 54, 94)
GRID_LINE = (58, 96, 146)
HULL = (104, 126, 150)
SUNK = (122, 58, 66)
TEXT = (235, 238, 255)
MUTED = (150, 166, 200)
HIT = (246, 92, 92)
MISS = (225, 235, 255)
GOOD = (72, 210, 150)
INFO = (38, 48, 78)


# ------------------------------------------------------------------ logic
def inside(r, c):
    return 0 <= r < SIZE and 0 <= c < SIZE


def ship_cells(start, length, vertical):
    r, c = start
    return [(r + i * vertical, c + i * (not vertical)) for i in range(length)]


class Fleet:
    def __init__(self):
        self.ships = []
        self.shots = set()
        self.hits = set()
        self.misses = set()

    def occupied(self):
        return {cell for ship in self.ships for cell in ship["cells"]}

    def can_place(self, start, length, vertical):
        cells = ship_cells(start, length, vertical)
        return all(inside(r, c) for r, c in cells) and not (set(cells) & self.occupied())

    def place(self, start, length, vertical):
        cells = ship_cells(start, length, vertical)
        self.ships.append({"cells": tuple(cells), "hits": set(), "sunk": False, "length": length})

    def randomize(self):
        for length in SHIPS:
            for _ in range(1000):
                start = (random.randrange(SIZE), random.randrange(SIZE))
                vertical = bool(random.randrange(2))
                if self.can_place(start, length, vertical):
                    self.place(start, length, vertical)
                    break
            else:
                for vertical in (False, True):
                    for r in range(SIZE):
                        for c in range(SIZE):
                            if self.can_place((r, c), length, vertical):
                                self.place((r, c), length, vertical)
                                break
                        else:
                            continue
                        break
                    else:
                        continue
                    break

    def fire(self, cell):
        """Returns (result, ship): 'repeat', 'miss', 'hit' or 'sunk'."""
        if cell in self.shots:
            return "repeat", None
        self.shots.add(cell)
        for ship in self.ships:
            if cell in ship["cells"]:
                ship["hits"].add(cell)
                self.hits.add(cell)
                if len(ship["hits"]) == len(ship["cells"]):
                    ship["sunk"] = True
                    return "sunk", ship
                return "hit", ship
        self.misses.add(cell)
        return "miss", None

    def all_sunk(self):
        return len(self.ships) == len(SHIPS) and all(ship["sunk"] for ship in self.ships)

    def sunk_count(self):
        return sum(1 for ship in self.ships if ship["sunk"])


class Hunter:
    """Simple AI: hunt around its own hits, otherwise shoot with odd/even parity."""
    def __init__(self):
        pass

    def choose(self, fleet):
        candidates = []
        for ship in fleet.ships:
            if ship["sunk"]:
                continue
            for r, c in ship["hits"]:
                for dr, dc in DIRECTIONS:
                    nr, nc = r + dr, c + dc
                    if inside(nr, nc) and (nr, nc) not in fleet.shots:
                        candidates.append((nr, nc))
        if candidates:
            return random.choice(candidates)
        free = [(r, c) for r in range(SIZE) for c in range(SIZE) if (r, c) not in fleet.shots]
        parity = [cell for cell in free if (cell[0] + cell[1]) % 2 == 0]
        return random.choice(parity or free)


# ------------------------------------------------------------------ game
class Game:
    def __init__(self):
        self.reset()

    def reset(self):
        self.player = Fleet()
        self.enemy = Fleet()
        self.hunter = Hunter()
        self.phase = "place"
        self.ship_index = 0
        self.vertical = False
        self.turn = "player"
        self.ai_due = None
        self.winner = None
        self.shots = 0
        self.status = "Расставьте 5 кораблей: клик по полю или P"
        self.message = ""

    def start_battle(self):
        if len(self.player.ships) < len(SHIPS):
            self.player = Fleet()
            self.player.randomize()
        self.enemy = Fleet()
        self.enemy.randomize()
        self.hunter = Hunter()
        self.phase = "battle"
        self.status = "Бой начинается — стреляйте по полю врага"
        self.message = "Ваш ход"

    def place_at(self, cell):
        if self.phase != "place":
            return
        if cell is None:
            return
        length = SHIPS[self.ship_index]
        if not self.player.can_place(cell, length, self.vertical):
            self.status = "Корабль не помещается здесь"
            return
        self.player.place(cell, length, self.vertical)
        self.ship_index += 1
        if self.ship_index == len(SHIPS):
            self.start_battle()
        else:
            self.status = "Корабль установлен. Следующий: длина %d" % SHIPS[self.ship_index]

    def random_place(self):
        if self.phase != "place":
            return
        self.player = Fleet()
        self.player.randomize()
        self.ship_index = len(SHIPS)
        self.start_battle()
        self.status = "Флот расставлен случайно. Ваш ход!"

    def player_fire(self, cell):
        if self.phase != "battle" or self.turn != "player" or self.ai_due is not None or cell is None:
            return
        result, ship = self.enemy.fire(cell)
        if result == "repeat":
            self.status = "Сюда вы уже стреляли"
            return
        self.shots += 1
        if result == "sunk":
            self.message = "Потоплен корабль длиной %d!" % ship["length"]
        elif result == "hit":
            self.message = "Попадание! Ещё выстрел"
        else:
            self.message = "Мимо"
        self.status = self.message
        if self.enemy.all_sunk():
            self.phase = "over"
            self.winner = "player"
            self.status = "Все корабли врага потоплены!"
            return
        if result == "miss":
            self.turn = "ai"
            self.ai_due = pygame.time.get_ticks() + 500

    def ai_fire(self, now):
        if self.phase != "battle" or self.turn != "ai" or self.ai_due is None or now < self.ai_due:
            return
        self.ai_due = None
        cell = self.hunter.choose(self.player)
        result, ship = self.player.fire(cell)
        if result == "sunk":
            self.message = "PC потопил корабль длиной %d" % ship["length"]
        elif result == "hit":
            self.message = "PC: попадание — ещё выстрел"
        else:
            self.message = "PC: мимо"
        self.status = self.message
        if self.player.all_sunk():
            self.phase = "over"
            self.winner = "ai"
            self.status = "Ваш флот потоплен!"
            return
        if result == "hit" or result == "sunk":
            self.ai_due = now + 450
        else:
            self.turn = "player"
            self.status += " | Ваш ход"


# ---------------------------------------------------------------- drawing
def center_text(screen, font, text, color, cx, cy):
    surf = font.render(text, True, color)
    screen.blit(surf, (cx - surf.get_width() // 2, cy - surf.get_height() // 2))


def cell_at(pos, ox, oy):
    x, y = pos
    if ox <= x < ox + GRID and oy <= y < oy + GRID:
        return (y - oy) // CELL, (x - ox) // CELL
    return None


def draw_grid(screen, fonts, ox, oy, fleet, hidden, preview=None):
    small = fonts[2]
    pygame.draw.rect(screen, (10, 16, 30), (ox - 4, oy - 4, GRID + 8, GRID + 8), border_radius=6)
    for r in range(SIZE):
        for c in range(SIZE):
            x, y = ox + c * CELL, oy + r * CELL
            pygame.draw.rect(screen, WATER if (r + c) % 2 == 0 else WATER_ALT, (x, y, CELL, CELL))
    if not hidden:
        for ship in fleet.ships:
            color = SUNK if ship["sunk"] else HULL
            for r, c in ship["cells"]:
                x, y = ox + c * CELL, oy + r * CELL
                pygame.draw.rect(screen, color, (x + 2, y + 2, CELL - 4, CELL - 4), border_radius=3)
    else:
        for ship in fleet.ships:
            if ship["sunk"]:
                for r, c in ship["cells"]:
                    x, y = ox + c * CELL, oy + r * CELL
                    pygame.draw.rect(screen, SUNK, (x + 2, y + 2, CELL - 4, CELL - 4), border_radius=3)
    for k in range(SIZE + 1):
        pygame.draw.line(screen, GRID_LINE, (ox + k * CELL, oy), (ox + k * CELL, oy + GRID), 1)
        pygame.draw.line(screen, GRID_LINE, (ox, oy + k * CELL), (ox + GRID, oy + k * CELL), 1)
    for r, c in fleet.misses:
        x, y = ox + c * CELL + CELL // 2, oy + r * CELL + CELL // 2
        pygame.draw.circle(screen, MISS, (x, y), 4)
    for r, c in fleet.hits:
        x, y = ox + c * CELL + CELL // 2, oy + r * CELL + CELL // 2
        pygame.draw.circle(screen, HIT, (x, y), 8)
        pygame.draw.circle(screen, (255, 210, 210), (x, y), 3)
    if preview:
        cells, valid = preview
        color = (80, 230, 150) if valid else (240, 90, 90)
        for r, c in cells:
            x, y = ox + c * CELL, oy + r * CELL
            if inside(r, c):
                pygame.draw.rect(screen, color, (x + 2, y + 2, CELL - 4, CELL - 4), 2)
    for k in range(SIZE):
        center_text(screen, small, str(k), MUTED, ox + k * CELL + CELL // 2, oy - 12)
        center_text(screen, small, str(k), MUTED, ox - 12, oy + k * CELL + CELL // 2)


def draw(screen, game, fonts, mouse):
    big, mid, small = fonts
    screen.fill(BG)
    center_text(screen, mid, "BATTLESHIP", TEXT, WIDTH // 2, 20)
    center_text(screen, small, game.status, GOOD if game.winner == "player" else TEXT, WIDTH // 2, 50)
    turn = "Ход: вы" if game.turn == "player" else "Ход: компьютер"
    center_text(screen, small, turn, MUTED, WIDTH // 2, 74)

    preview = None
    if game.phase == "place":
        cell = cell_at(mouse, LX, GY)
        if cell:
            length = SHIPS[game.ship_index]
            cells = ship_cells(cell, length, game.vertical)
            preview = (cells, game.player.can_place(cell, length, game.vertical))

    draw_grid(screen, fonts, LX, GY, game.player, False, preview)
    draw_grid(screen, fonts, RX, GY, game.enemy, True)

    center_text(screen, small, "ВАШ ФЛОТ", TEXT, LX + GRID // 2, GY + GRID + 16)
    center_text(screen, small, "ФЛОТ ВРАГА", TEXT, RX + GRID // 2, GY + GRID + 16)

    px = LX + GRID + 16
    pygame.draw.rect(screen, INFO, (px, GY, RX - px - 12, GRID), border_radius=8)
    center_text(screen, small, "COUNTS", MUTED, px + 45, GY + 20)
    center_text(screen, small, "You  %d/%d" % (game.player.sunk_count(), len(SHIPS)), TEXT, px + 45, GY + 44)
    center_text(screen, small, "PC  %d/%d" % (game.enemy.sunk_count(), len(SHIPS)), TEXT, px + 45, GY + 66)
    pygame.draw.line(screen, GRID_LINE, (px + 8, GY + 86), (px + 82, GY + 86), 1)
    pygame.draw.circle(screen, HIT, (px + 20, GY + 108), 7)
    center_text(screen, small, "hit", MUTED, px + 52, GY + 108)
    pygame.draw.circle(screen, MISS, (px + 20, GY + 132), 4)
    center_text(screen, small, "miss", MUTED, px + 54, GY + 132)
    pygame.draw.line(screen, GRID_LINE, (px + 8, GY + 154), (px + 82, GY + 154), 1)
    if game.phase == "place":
        center_text(screen, small, "Length %d" % SHIPS[game.ship_index], GOOD, px + 45, GY + 178)
        center_text(screen, small, "V" if game.vertical else "H", TEXT, px + 45, GY + 200)
    else:
        center_text(screen, small, "Shots %d" % game.shots, TEXT, px + 45, GY + 178)
        center_text(screen, small, game.message[:14], MUTED, px + 45, GY + 200)
    pygame.draw.rect(screen, (46, 62, 100), (px + 4, GY + 220, 82, 30), border_radius=6)
    center_text(screen, small, "P: random", TEXT, px + 45, GY + 235)

    center_text(screen, small, "LMB: place / fire    Space: rotate    P: auto-place", TEXT, WIDTH // 2, 450)
    center_text(screen, small, "R,N: new game    Esc: quit", MUTED, WIDTH // 2, 470)

    if game.winner:
        overlay = pygame.Surface((WIDTH, HEIGHT))
        overlay.set_alpha(190)
        overlay.fill((8, 10, 22))
        screen.blit(overlay, (0, 0))
        pygame.draw.rect(screen, PANEL, (110, 155, 420, 170), border_radius=14)
        pygame.draw.rect(screen, GOOD if game.winner == "player" else HIT,
                         (110, 155, 420, 170), 3, border_radius=14)
        title = "Победа! Флот врага уничтожен" if game.winner == "player" else "Поражение: флот потоплен"
        center_text(screen, mid, title, GOOD if game.winner == "player" else TEXT, WIDTH // 2, 205)
        center_text(screen, small, "Выстрелов: %d" % game.shots, MUTED, WIDTH // 2, 245)
        center_text(screen, mid, "Press R to play again", TEXT, WIDTH // 2, 285)


def quit_game():
    pygame.quit()
    sys.exit()


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Battleship - PixelVault")
    clock = pygame.time.Clock()
    fonts = (pygame.font.Font(None, 44), pygame.font.Font(None, 28), pygame.font.Font(None, 18))
    game = Game()
    while True:
        now = pygame.time.get_ticks()
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                quit_game()
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    quit_game()
                elif e.key in (pygame.K_r, pygame.K_n):
                    game.reset()
                elif e.key == pygame.K_p:
                    game.random_place()
                elif e.key == pygame.K_SPACE:
                    game.vertical = not game.vertical
            elif e.type == pygame.MOUSEBUTTONDOWN:
                x, y = e.pos
                random_box = (LX + GRID + 20, GY + 220, 82, 30)
                if e.button == 1 and random_box[0] <= x <= random_box[0] + random_box[2] \
                        and random_box[1] <= y <= random_box[1] + random_box[3]:
                    game.random_place()
                elif game.phase == "place" and e.button == 3:
                    game.vertical = not game.vertical
                elif e.button == 1:
                    cell = cell_at(e.pos, LX, GY)
                    if cell and game.phase == "place":
                        game.place_at(cell)
                    elif cell and game.phase == "battle":
                        game.player_fire(cell)
        game.ai_fire(now)
        draw(screen, game, fonts, pygame.mouse.get_pos())
        pygame.display.flip()
        clock.tick(FPS)


if __name__ == "__main__":
    main()
