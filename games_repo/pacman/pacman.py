#!/usr/bin/env python3
"""PixelVault: компактный Pac-Man с лабиринтом, привидениями и уровнями."""

import random
import sys

import pygame

WIDTH, HEIGHT = 640, 580
FPS = 60
TILE = 24
COLS, ROWS = 19, 21
BOARD_X = (WIDTH - COLS * TILE) // 2
BOARD_Y = 44
MAX_LEVELS = 3

MAZE = [
    "###################",
    "#o.......#.#.....o#",
    "#.##.###.#.#.###.##",
    "#.##.###.#.#.###.##",
    "#.................#",
    "#.##.#.#####.#.##.#",
    "#.##.#.#####.#.##.#",
    "#......#...#......#",
    "######.##-##.######",
    "#.......   #......#",
    "#.####.##-##.####.#",
    "#......#...#......#",
    "#.####.#####.####.#",
    "#.................#",
    "#.##.###.###.##.#.#",
    "#.##.###.###.##.#.#",
    "#o..#.....#...#..o#",
    "###.#.#.#.#.#.#.###",
    "#.....#...#.......#",
    "#.................#",
    "###################",
]

BG = (7, 9, 24)
WALL = (55, 105, 255)
WALL_DARK = (18, 22, 70)
GATE = (255, 120, 200)
DOT = (255, 215, 130)
POWER = (255, 245, 200)
YELLOW = (255, 224, 60)
WHITE = (235, 242, 255)
FRIGHT = (60, 120, 255)
GHOST_COLORS = [(255, 70, 80), (255, 150, 210), (70, 225, 235)]

UP = (0, -1)
DOWN = (0, 1)
LEFT = (-1, 0)
RIGHT = (1, 0)
STOP = (0, 0)
DIRS = (UP, LEFT, DOWN, RIGHT)
KEY_DIRS = {
    pygame.K_UP: UP,
    pygame.K_w: UP,
    pygame.K_DOWN: DOWN,
    pygame.K_s: DOWN,
    pygame.K_LEFT: LEFT,
    pygame.K_a: LEFT,
    pygame.K_RIGHT: RIGHT,
    pygame.K_d: RIGHT,
}


def opposite(direction):
    return (-direction[0], -direction[1])


def walkable(x, y):
    return 0 <= x < COLS and 0 <= y < ROWS and MAZE[y][x] != "#"


class Actor:
    """Движение по центрам тайлов: повороты возможны только на перекрёстке."""

    def __init__(self, x, y, direction=STOP, speed=6.0):
        self.x = float(x)
        self.y = float(y)
        self.direction = direction
        self.wanted = direction
        self.speed = speed
        self.on_center = True

    def tile(self):
        return int(round(self.x)), int(round(self.y))

    def update(self, dt):
        remaining = self.speed * dt
        steps = 0
        while remaining > 1e-6 and steps < 10:
            steps += 1
            tx, ty = self.tile()
            if abs(self.x - tx) < 1e-6 and abs(self.y - ty) < 1e-6:
                self.x, self.y = float(tx), float(ty)
                self.on_center = True
                if walkable(tx + self.wanted[0], ty + self.wanted[1]):
                    self.direction = self.wanted
                if not walkable(tx + self.direction[0], ty + self.direction[1]):
                    self.direction = STOP
                    return
            else:
                self.on_center = False

            dx, dy = self.direction
            if (dx, dy) == STOP:
                return

            if dx:
                target = tx + dx
                dist = abs(target - self.x)
            else:
                target = ty + dy
                dist = abs(target - self.y)
            if dist < 1e-6:
                dist = 1.0

            step = min(remaining, dist)
            nx, ny = self.x + dx * step, self.y + dy * step
            if not walkable(int(round(nx)), int(round(ny))):
                self.x, self.y = float(tx), float(ty)
                self.direction = STOP
                return

            self.x, self.y = nx, ny
            remaining -= step
            if step >= dist - 1e-6:
                if dx:
                    self.x = float(tx + dx)
                if dy:
                    self.y = float(ty + dy)
                self.on_center = True


class Ghost(Actor):
    def __init__(self, x, y, style, color, base_speed, direction):
        super().__init__(x, y, direction, base_speed)
        self.style = style
        self.color = color
        self.base_speed = base_speed
        self.frightened = False
        self.disabled = 0.0

    def choose_direction(self, player):
        tx, ty = self.tile()
        options = [d for d in DIRS if walkable(tx + d[0], ty + d[1])]
        if not options:
            return
        forward = [d for d in options if d != opposite(self.direction)]
        pool = forward or options

        if self.frightened:
            self.wanted = random_choice(pool)
            return

        px, py = player.tile()
        if self.style == 0:
            target = (px, py)
        elif self.style == 1:
            target = (px + player.direction[0] * 3, py + player.direction[1] * 3)
        else:
            target = (int(round(2 * px - self.x)), int(round(2 * py - self.y)))

        best, best_cost = pool[0], 10**9
        for d in pool:
            nx, ny = tx + d[0], ty + d[1]
            cost = abs(nx - target[0]) + abs(ny - target[1])
            cost += random_choice((0.0, 0.1, 0.2))
            if cost < best_cost:
                best, best_cost = d, cost
        self.wanted = best

    def reverse(self):
        self.wanted = opposite(self.direction)
        if self.wanted == STOP:
            self.wanted = self.direction

    def update(self, dt, player):
        if self.disabled > 0.0:
            self.disabled = max(0.0, self.disabled - dt)
            return
        if self.on_center:
            self.choose_direction(player)
        self.speed = self.base_speed * (0.62 if self.frightened else 1.0)
        super().update(dt)


def random_choice(seq):
    return random.choice(seq)


class PacmanGame:
    def __init__(self):
        self.font = pygame.font.Font(None, 21)
        self.small = pygame.font.Font(None, 17)
        self.big = pygame.font.Font(None, 42)
        self.reset()

    def reset(self):
        self.score = 0
        self.lives = 3
        self.level = 1
        self.start_level()

    def start_level(self):
        self.grid = [list(row) for row in MAZE]
        self.dots = {
            (x, y)
            for y, row in enumerate(self.grid)
            for x, ch in enumerate(row)
            if ch in ".o"
        }
        self.total_dots = len(self.dots)
        bonus = self.level - 1
        self.player = Actor(9, 18, LEFT, 5.9 + 0.35 * bonus)
        self.ghosts = [
            Ghost(8, 9, 0, GHOST_COLORS[0], 4.5 + 0.40 * bonus, LEFT),
            Ghost(9, 9, 1, GHOST_COLORS[1], 4.3 + 0.38 * bonus, RIGHT),
            Ghost(10, 9, 2, GHOST_COLORS[2], 4.7 + 0.42 * bonus, LEFT),
        ]
        self.frightened = 0.0
        self.chain = 0
        self.state = "playing"
        self.timer = 0.0

    def respawn(self):
        self.player = Actor(9, 18, LEFT, self.player.speed)
        for i, ghost in enumerate(self.ghosts):
            ghost.x, ghost.y = 8 + i, 9
            ghost.direction = LEFT if i != 1 else RIGHT
            ghost.wanted = ghost.direction
            ghost.disabled = 0.6
            ghost.frightened = False
            ghost.on_center = True
        self.frightened = 0.0
        self.chain = 0
        self.state = "playing"

    def next_level(self):
        if self.state != "levelclear":
            return
        if self.level >= MAX_LEVELS:
            self.state = "win"
        else:
            self.level += 1
            self.start_level()

    def handle_keys(self):
        pressed = pygame.key.get_pressed()
        for key, direction in KEY_DIRS.items():
            if pressed[key]:
                self.player.wanted = direction

    def collect_dots(self):
        px, py = self.player.x, self.player.y
        for dot in list(self.dots):
            x, y = dot
            if abs(px - x) < 0.45 and abs(py - y) < 0.45:
                kind = self.grid[y][x]
                self.grid[y][x] = " "
                self.dots.remove(dot)
                if kind == "o":
                    self.score += 50
                    self.frightened = max(4.0, 7.0 - 0.6 * (self.level - 1))
                    self.chain = 0
                    for ghost in self.ghosts:
                        ghost.frightened = True
                        ghost.reverse()
                else:
                    self.score += 10

    def check_ghosts(self):
        if self.state != "playing":
            return
        for ghost in self.ghosts:
            if ghost.disabled > 0.0:
                continue
            if abs(self.player.x - ghost.x) < 0.55 and abs(self.player.y - ghost.y) < 0.55:
                if self.frightened > 0.0:
                    self.score += 200 * (2 ** min(self.chain, 3))
                    self.chain += 1
                    ghost.x, ghost.y = 8 + self.ghosts.index(ghost), 9
                    ghost.direction = LEFT
                    ghost.wanted = LEFT
                    ghost.disabled = 1.0
                    ghost.frightened = False
                    ghost.on_center = True
                else:
                    self.lives -= 1
                    self.state = "dying"
                    self.timer = 1.1
                    return

    def update(self, dt):
        dt = min(dt, 0.05)
        if self.state == "playing":
            self.handle_keys()
            self.player.update(dt)
            if self.frightened > 0.0:
                self.frightened = max(0.0, self.frightened - dt)
                if self.frightened == 0.0:
                    self.chain = 0
            for ghost in self.ghosts:
                ghost.frightened = self.frightened > 0.0
                ghost.update(dt, self.player)
            self.collect_dots()
            self.check_ghosts()
            if self.state == "playing" and not self.dots:
                self.score += self.lives * 100
                self.state = "levelclear" if self.level < MAX_LEVELS else "win"
                self.timer = 2.6
        elif self.state == "dying":
            self.timer -= dt
            if self.timer <= 0.0:
                if self.lives > 0:
                    self.respawn()
                else:
                    self.state = "gameover"
        elif self.state == "levelclear":
            self.timer -= dt
            if self.timer <= 0.0:
                self.next_level()

    def screen_pos(self, x, y):
        return BOARD_X + x * TILE + TILE // 2, BOARD_Y + y * TILE + TILE // 2

    def draw_maze(self, screen):
        for y, row in enumerate(self.grid):
            for x, ch in enumerate(row):
                rect = pygame.Rect(BOARD_X + x * TILE, BOARD_Y + y * TILE, TILE, TILE)
                if ch == "#":
                    pygame.draw.rect(screen, WALL_DARK, rect)
                    pygame.draw.rect(screen, WALL, rect, 1)
                    pygame.draw.line(screen, (80, 140, 255), rect.topleft, rect.topright)
                elif ch == "-":
                    pygame.draw.rect(screen, GATE, rect.inflate(-4, -8))

    def draw_dots(self, screen):
        pulse = 2 + int(2 * pygame.time.get_ticks() / 250) % 3
        for x, y in self.dots:
            cx, cy = self.screen_pos(x, y)
            if self.grid[y][x] == "o":
                pygame.draw.circle(screen, POWER, (cx, cy), pulse + 3)
                pygame.draw.circle(screen, YELLOW, (cx, cy), pulse)
            else:
                pygame.draw.circle(screen, DOT, (cx, cy), 2)

    def draw_pacman(self, screen):
        if self.state == "dying" and int(self.timer * 10) % 2 == 0:
            return
        cx, cy = self.screen_pos(self.player.x, self.player.y)
        r = int(TILE * 0.43)
        pygame.draw.circle(screen, YELLOW, (cx, cy), r)
        mouth = 4 + (pygame.time.get_ticks() // 90) % 4 * 3
        dx, dy = self.player.direction
        if dx > 0:
            tri = [(cx, cy), (cx + r + 2, cy - mouth), (cx + r + 2, cy + mouth)]
        elif dx < 0:
            tri = [(cx, cy), (cx - r - 2, cy - mouth), (cx - r - 2, cy + mouth)]
        elif dy > 0:
            tri = [(cx, cy), (cx - mouth, cy + r + 2), (cx + mouth, cy + r + 2)]
        elif dy < 0:
            tri = [(cx, cy), (cx - mouth, cy - r - 2), (cx + mouth, cy - r - 2)]
        else:
            tri = None
        if tri:
            pygame.draw.polygon(screen, BG, tri)
        pygame.draw.circle(screen, (20, 20, 30), (cx, cy - r // 3), 2)

    def draw_ghost(self, screen, ghost):
        cx, cy = self.screen_pos(ghost.x, ghost.y)
        r = int(TILE * 0.40)
        body = FRIGHT if self.frightened > 0.0 and ghost.disabled <= 0.0 else ghost.color
        if ghost.disabled > 0.0:
            pygame.draw.circle(screen, WHITE, (cx - 5, cy - 3), 5)
            pygame.draw.circle(screen, WHITE, (cx + 5, cy - 3), 5)
            pygame.draw.circle(screen, WALL_DARK, (cx - 5, cy - 3), 2)
            pygame.draw.circle(screen, WALL_DARK, (cx + 5, cy - 3), 2)
            return
        pygame.draw.circle(screen, body, (cx, cy - 2), r)
        pygame.draw.rect(screen, body, (cx - r, cy - 2, 2 * r, r + 2))
        for i in range(3):
            bx = cx - r + i * r
            pygame.draw.polygon(screen, body, [(bx, cy + r), (bx + r // 2, cy + r - 6), (bx + r, cy + r)])
        pygame.draw.circle(screen, WHITE, (cx - 5, cy - 3), 5)
        pygame.draw.circle(screen, WHITE, (cx + 5, cy - 3), 5)
        dx, dy = ghost.direction
        if self.frightened > 0.0:
            pygame.draw.circle(screen, FRIGHT, (cx - 5, cy - 3), 2)
            pygame.draw.circle(screen, FRIGHT, (cx + 5, cy - 3), 2)
        else:
            pygame.draw.circle(screen, WALL_DARK, (cx - 5 + dx * 2, cy - 3 + dy * 2), 2)
            pygame.draw.circle(screen, WALL_DARK, (cx + 5 + dx * 2, cy - 3 + dy * 2), 2)

    def draw_hud(self, screen):
        items = [
            (f"SCORE {self.score}", 16, YELLOW),
            (f"LIVES {self.lives}", 178, (255, 120, 130)),
            (f"LEVEL {self.level}/{MAX_LEVELS}", 300, (110, 220, 255)),
            (f"DOTS {len(self.dots)}/{self.total_dots}", 455, DOT),
        ]
        for text, x, color in items:
            screen.blit(self.font.render(text, True, color), (x, 13))

    def draw_hint(self, screen):
        hint = " arrows / WASD: move   •   Power: eat ghosts   •   R/N: restart   •   ESC: exit"
        screen.blit(self.small.render(hint, True, (150, 165, 200)), (14, HEIGHT - 24))

    def draw_overlay(self, screen):
        if self.state == "playing":
            return
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 175))
        screen.blit(shade, (0, 0))

        if self.state == "dying":
            title, color, sub = "ЖИЗНЬ ПОТЕРЯНА", (255, 120, 130), "Возрождение..."
        elif self.state == "levelclear":
            title, color, sub = f"УРОВЕНЬ {self.level} ПРОЙДЕН!", YELLOW, "ENTER: следующий уровень"
        elif self.state == "win":
            title, color, sub = "ВЫ ПОБЕДИЛИ!", YELLOW, f"Финальный счёт: {self.score}"
        else:
            title, color, sub = "ИГРА ОКОНЧЕНА", (255, 120, 130), f"Счёт: {self.score}"

        panel = pygame.Rect(80, 220, WIDTH - 160, 138)
        pygame.draw.rect(screen, (16, 20, 50), panel)
        pygame.draw.rect(screen, color, panel, 2)
        center = panel.centerx
        screen.blit(self.big.render(title, True, color), self.big.render(title, True, color).get_rect(center=(center, panel.y + 38)))
        screen.blit(self.font.render(sub, True, WHITE), self.font.render(sub, True, WHITE).get_rect(center=(center, panel.y + 82)))
        line = "Press R to play again"
        if self.state == "levelclear":
            line = "ENTER: next level   •   Press R to play again"
        screen.blit(self.font.render(line, True, DOT), self.font.render(line, True, DOT).get_rect(center=(center, panel.y + 112)))

    def draw(self, screen):
        screen.fill(BG)
        pygame.draw.rect(screen, (12, 16, 40), (BOARD_X - 4, BOARD_Y - 4, COLS * TILE + 8, ROWS * TILE + 8))
        self.draw_maze(screen)
        self.draw_dots(screen)
        self.draw_pacman(screen)
        for ghost in self.ghosts:
            self.draw_ghost(screen, ghost)
        self.draw_hud(screen)
        self.draw_hint(screen)
        self.draw_overlay(screen)


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("PixelVault — Pac-Man")
    clock = pygame.time.Clock()
    game = PacmanGame()
    running = True

    while running:
        dt = clock.tick(FPS) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key in (pygame.K_r, pygame.K_n):
                    game.reset()
                elif event.key in (pygame.K_RETURN, pygame.K_SPACE) and game.state == "levelclear":
                    game.next_level()
                elif event.key in KEY_DIRS:
                    game.player.wanted = KEY_DIRS[event.key]
        if not running:
            break
        game.update(dt)
        game.draw(screen)
        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
