#!/usr/bin/env python3
"""PixelVault: Whack-a-Mole — 3x3 лунки, комбо, таймер и десять промахов."""

import random
import sys

import pygame

WIDTH, HEIGHT = 640, 480
FPS = 60
HUD_H = 52
HINT_H = 34
BOARD_BOTTOM = HEIGHT - HINT_H
GAME_TIME = 60.0
MAX_MISSES = 10
TARGET_SCORE = 300
GRID = 3
SPACING_X = 155
SPACING_Y = 100
FIRST_X = 165
FIRST_Y = 136
HOLE_RX = 48
HOLE_RY = 19

BG_TOP = (12, 24, 48)
BG_BOTTOM = (24, 76, 64)
HOLE_DARK = (8, 10, 20)
RIM = (116, 88, 62)
RIM_LIGHT = (190, 150, 100)
MOLE = (176, 122, 86)
MOLE_LIGHT = (214, 166, 120)
GRASS = (62, 170, 96)
WHITE = (240, 248, 255)
YELLOW = (255, 220, 70)
RED = (255, 100, 110)
GREEN = (120, 255, 160)


class Hole:
    def __init__(self, col, row):
        self.col = col
        self.row = row
        self.cx = FIRST_X + col * SPACING_X
        self.cy = FIRST_Y + row * SPACING_Y
        self.state = "empty"
        self.rise = 0.0
        self.timer = 0.0
        self.duration = 1.0

    def activate(self, duration):
        self.state = "rising"
        self.rise = 0.0
        self.timer = 0.0
        self.duration = duration

    def hit(self):
        self.state = "hitting"
        self.timer = 0.0

    def escape(self):
        self.state = "falling"
        self.timer = 0.0

    def is_hittable(self):
        return self.state in ("rising", "up")

    def is_busy(self):
        return self.state != "empty"

    def contains(self, pos):
        dx = (pos[0] - self.cx) / (HOLE_RX + 6)
        dy = (pos[1] - (self.cy + 8)) / (HOLE_RY + 26)
        return dx * dx + dy * dy <= 1.0

    def update(self, dt):
        escaped = False
        if self.state == "rising":
            self.timer += dt
            self.rise = min(1.0, self.timer / 0.16)
            if self.rise >= 1.0:
                self.state = "up"
                self.timer = 0.0
        elif self.state == "up":
            self.timer += dt
            if self.timer >= self.duration:
                self.escape()
                escaped = True
        elif self.state == "hitting":
            self.timer += dt
            self.rise = max(0.0, 1.0 - self.timer / 0.18)
            if self.rise <= 0.0:
                self.state = "empty"
                self.timer = 0.0
        elif self.state == "falling":
            self.timer += dt
            self.rise = max(0.0, 1.0 - self.timer / 0.20)
            if self.rise <= 0.0:
                self.state = "empty"
                self.timer = 0.0
        return escaped


class WhackGame:
    def __init__(self):
        self.font = pygame.font.Font(None, 22)
        self.small = pygame.font.Font(None, 17)
        self.big = pygame.font.Font(None, 42)
        self.reset()

    def reset(self):
        self.holes = [Hole(col, row) for row in range(GRID) for col in range(GRID)]
        self.score = 0
        self.combo = 0
        self.best_combo = 0
        self.misses = 0
        self.time_left = GAME_TIME
        self.elapsed = 0.0
        self.spawn_timer = 0.5
        self.state = "ready"
        self.message = ""
        self.message_timer = 0.0

    def start(self):
        if self.state == "ready":
            self.state = "playing"

    @property
    def difficulty(self):
        return min(1.0, self.elapsed / GAME_TIME + self.score / (TARGET_SCORE * 2))

    def spawn_mole(self):
        free = [hole for hole in self.holes if not hole.is_busy()]
        if not free:
            return
        d = self.difficulty
        duration = max(0.48, 1.10 - 0.56 * d)
        random.choice(free).activate(duration)

    def register_miss(self):
        self.misses += 1
        self.combo = 0
        self.message = "ПРОМАХ!"
        self.message_timer = 0.55
        if self.misses >= MAX_MISSES:
            self.finish("gameover")

    def finish(self, state):
        self.state = state
        self.message_timer = 0.0

    def click(self, pos):
        if self.state == "ready":
            self.start()
            return
        if self.state in ("gameover", "win"):
            self.reset()
            self.start()
            return
        if pos[1] < HUD_H or pos[1] > BOARD_BOTTOM:
            return

        for hole in self.holes:
            if hole.contains(pos):
                if hole.is_hittable():
                    hole.hit()
                    self.combo += 1
                    self.best_combo = max(self.best_combo, self.combo)
                    gain = 10 * min(self.combo, 5)
                    self.score += gain
                    self.message = f"+{gain}  x{self.combo}"
                    self.message_timer = 0.5
                    if self.score >= TARGET_SCORE:
                        self.finish("win")
                else:
                    self.register_miss()
                return
        self.register_miss()

    def update(self, dt):
        dt = min(dt, 0.05)
        if self.message_timer > 0.0:
            self.message_timer = max(0.0, self.message_timer - dt)
        if self.state != "playing":
            return

        self.elapsed += dt
        self.time_left = max(0.0, GAME_TIME - self.elapsed)
        if self.time_left <= 0.0:
            self.finish("win" if self.score >= TARGET_SCORE else "gameover")
            return

        for hole in self.holes:
            if hole.update(dt) and self.state == "playing":
                self.register_miss()
        if self.state != "playing":
            return

        self.spawn_timer -= dt
        if self.spawn_timer <= 0.0:
            max_active = 1 if self.score < 100 else 2 if self.score < 220 else 3
            active = sum(1 for hole in self.holes if hole.is_busy())
            if active < max_active:
                self.spawn_mole()
            d = self.difficulty
            self.spawn_timer = random.uniform(max(0.22, 0.58 - 0.30 * d), max(0.40, 1.00 - 0.58 * d))

    def draw_hud(self, screen):
        pygame.draw.rect(screen, (8, 12, 30), (0, 0, WIDTH, HUD_H))
        screen.blit(self.font.render(f"SCORE {self.score}/{TARGET_SCORE}", True, YELLOW), (14, 10))
        screen.blit(self.font.render(f"COMBO x{min(self.combo, 9)}", True, GREEN), (215, 10))
        screen.blit(self.font.render(f"MISSES {self.misses}/{MAX_MISSES}", True, RED), (350, 10))
        screen.blit(self.font.render(f"TIME {int(self.time_left):02d}s", True, WHITE), (520, 10))
        bar = pygame.Rect(14, 39, WIDTH - 28, 5)
        pygame.draw.rect(screen, (40, 50, 70), bar)
        filled = int(bar.width * self.time_left / GAME_TIME)
        pygame.draw.rect(screen, GREEN if self.time_left > 15 else RED, (bar.x, bar.y, filled, bar.height))

    def draw_hint(self, screen):
        pygame.draw.rect(screen, (8, 12, 30), (0, BOARD_BOTTOM, WIDTH, HINT_H))
        hint = " CLICK: hit mole   •   R/N: restart   •   ESC: exit"
        screen.blit(self.small.render(hint, True, (165, 185, 215)), (14, BOARD_BOTTOM + 10))

    def draw_hole(self, screen, hole):
        back = pygame.Rect(hole.cx - HOLE_RX, hole.cy - HOLE_RY, HOLE_RX * 2, HOLE_RY * 2)
        pygame.draw.ellipse(screen, HOLE_DARK, back)
        pygame.draw.ellipse(screen, RIM, back, 3)

        if hole.rise > 0.0:
            lift = hole.rise * 38
            by = hole.cy + 10 - lift
            body_color = MOLE_LIGHT if hole.state == "hitting" else MOLE
            pygame.draw.ellipse(screen, body_color, (hole.cx - 25, by - 18, 50, 46))
            pygame.draw.circle(screen, body_color, (hole.cx, by - 16), 24)
            pygame.draw.circle(screen, MOLE_LIGHT, (hole.cx - 20, by - 30), 7)
            pygame.draw.circle(screen, MOLE_LIGHT, (hole.cx + 20, by - 30), 7)
            pygame.draw.circle(screen, (250, 225, 190), (hole.cx - 8, by - 20), 5)
            pygame.draw.circle(screen, (250, 225, 190), (hole.cx + 8, by - 20), 5)
            if hole.state == "hitting":
                for ex in (hole.cx - 8, hole.cx + 8):
                    pygame.draw.line(screen, (40, 30, 30), (ex - 3, by - 23), (ex + 3, by - 17), 2)
                    pygame.draw.line(screen, (40, 30, 30), (ex + 3, by - 23), (ex - 3, by - 17), 2)
            else:
                pygame.draw.circle(screen, (30, 24, 26), (hole.cx - 7, by - 20), 2)
                pygame.draw.circle(screen, (30, 24, 26), (hole.cx + 9, by - 20), 2)
            pygame.draw.ellipse(screen, (255, 170, 170), (hole.cx - 5, by - 11, 10, 7))
            if hole.state == "hitting":
                for i in (-1, 1):
                    star_x = hole.cx + i * 34
                    pygame.draw.line(screen, YELLOW, (star_x - 5, by - 42), (star_x + 5, by - 42), 2)
                    pygame.draw.line(screen, YELLOW, (star_x, by - 47), (star_x, by - 37), 2)

        front = pygame.Rect(hole.cx - HOLE_RX, hole.cy + 2, HOLE_RX * 2, HOLE_RY * 2)
        pygame.draw.arc(screen, RIM_LIGHT, front, 0, 3.14159, 3)

    def draw_mallet(self, screen):
        mx, my = pygame.mouse.get_pos()
        if my < HUD_H or my > BOARD_BOTTOM:
            return
        pygame.draw.line(screen, (95, 60, 40), (mx - 22, my + 28), (mx + 2, my + 2), 7)
        pygame.draw.rect(screen, (150, 95, 60), (mx - 12, my - 14, 28, 20))
        pygame.draw.rect(screen, (205, 155, 100), (mx - 9, my - 11, 22, 14))

    def draw_background(self, screen):
        for y in range(HUD_H, BOARD_BOTTOM, 4):
            t = (y - HUD_H) / max(1, BOARD_BOTTOM - HUD_H)
            color = tuple(int(BG_TOP[i] * (1 - t) + BG_BOTTOM[i] * t) for i in range(3))
            pygame.draw.rect(screen, color, (0, y, WIDTH, 4))
        for x in range(0, WIDTH, 32):
            height = 4 + (x // 32 % 3) * 2
            pygame.draw.line(screen, GRASS, (x + 4, BOARD_BOTTOM - 6), (x + 4, BOARD_BOTTOM - 6 - height), 2)

    def draw_overlay(self, screen):
        if self.state == "playing":
            return
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 165))
        screen.blit(shade, (0, 0))
        panel = pygame.Rect(70, 148, WIDTH - 140, 186)
        color = YELLOW if self.state in ("ready", "win") else RED
        pygame.draw.rect(screen, (14, 20, 44), panel)
        pygame.draw.rect(screen, color, panel, 2)

        if self.state == "ready":
            title, lines = "WHACK-A-MOLE", ["Кликни по кротам за 60 секунд", "CLICK to start", "Press R to play again"]
        elif self.state == "win":
            title, lines = "ПОБЕДА!", [f"Счёт: {self.score}   •   Комбо x{self.best_combo}", "Все кроты повержены!", "Press R to play again"]
        else:
            reason = "10 промахов" if self.misses >= MAX_MISSES else "Время вышло"
            title, lines = "ИГРА ОКОНЧЕНА", [reason, f"Счёт: {self.score}   •   Комбо x{self.best_combo}", "Press R to play again"]

        title_surf = self.big.render(title, True, color)
        screen.blit(title_surf, title_surf.get_rect(center=(panel.centerx, panel.y + 40)))
        for i, text in enumerate(lines):
            surf = self.font.render(text, True, WHITE if i < 2 else (255, 220, 120))
            screen.blit(surf, surf.get_rect(center=(panel.centerx, panel.y + 94 + i * 30)))

    def draw(self, screen):
        self.draw_background(screen)
        for hole in self.holes:
            self.draw_hole(screen, hole)
        if self.message_timer > 0.0 and self.state == "playing":
            surf = self.font.render(self.message, True, YELLOW if "+" in self.message else RED)
            screen.blit(surf, surf.get_rect(center=(WIDTH // 2, HUD_H + 24)))
        self.draw_mallet(screen)
        self.draw_hud(screen)
        self.draw_hint(screen)
        self.draw_overlay(screen)


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("PixelVault — Whack-a-Mole")
    clock = pygame.time.Clock()
    game = WhackGame()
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
                elif event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    game.start()
            elif event.type == pygame.MOUSEBUTTONDOWN:
                game.click(event.pos)
        if not running:
            break
        game.update(dt)
        game.draw(screen)
        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
