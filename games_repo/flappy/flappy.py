#!/usr/bin/env python3
"""PixelVault: Flappy Bird в стиле пиксель-неон: трубы, очки и рекорд."""

import math
import random
import sys

import pygame

WIDTH, HEIGHT = 480, 600
FPS = 60
HUD_H = 42
GROUND_Y = 540
HINT_Y = 562
BIRD_X = 132
BIRD_R = 14
GRAVITY = 1150.0
FLAP_VY = -330.0
MAX_FALL = 430.0
PIPE_W = 62
BASE_GAP = 156
MIN_GAP = 112
BASE_SPEED = 150.0
MAX_SPEED = 250.0
WIN_SCORE = 30

SKY_TOP = (18, 24, 70)
SKY_BOTTOM = (240, 116, 88)
GROUND = (52, 74, 56)
GROUND_TOP = (100, 220, 130)
PIPE = (70, 220, 130)
PIPE_DARK = (18, 90, 70)
WHITE = (240, 248, 255)
YELLOW = (255, 220, 70)
ORANGE = (255, 140, 70)


class Bird:
    def __init__(self):
        self.y = 220.0
        self.vy = 0.0

    def reset(self):
        self.y = 220.0
        self.vy = 0.0

    def flap(self):
        self.vy = FLAP_VY

    def update(self, dt):
        self.vy = min(self.vy + GRAVITY * dt, MAX_FALL)
        self.y += self.vy * dt
        if self.y < HUD_H + BIRD_R:
            self.y = float(HUD_H + BIRD_R)
            self.vy = 0.0


class Pipe:
    def __init__(self, x, gap_y, gap):
        self.x = float(x)
        self.gap_y = gap_y
        self.gap = gap
        self.scored = False

    def rects(self):
        top_bottom = self.gap_y - self.gap // 2
        bottom_top = self.gap_y + self.gap // 2
        top = pygame.Rect(int(self.x), HUD_H, PIPE_W, max(1, top_bottom - HUD_H))
        bottom = pygame.Rect(int(self.x), bottom_top, PIPE_W, max(1, GROUND_Y - bottom_top))
        return top, bottom


def hits_rect(cx, cy, radius, rect):
    nearest_x = max(rect.left, min(cx, rect.right))
    nearest_y = max(rect.top, min(cy, rect.bottom))
    return (cx - nearest_x) ** 2 + (cy - nearest_y) ** 2 <= radius ** 2


class FlappyGame:
    def __init__(self):
        self.font = pygame.font.Font(None, 22)
        self.small = pygame.font.Font(None, 17)
        self.big = pygame.font.Font(None, 40)
        self.best = 0
        self.reset()

    def reset(self):
        self.bird = Bird()
        self.pipes = []
        self.score = 0
        self.state = "ready"
        self.scroll = 0.0
        self.spawn_timer = 1.4
        self.pipes.append(Pipe(WIDTH + 130, 240, BASE_GAP))

    def add_pipe(self, x=None):
        gap = max(MIN_GAP, BASE_GAP - self.score * 2)
        low = HUD_H + gap // 2 + 36
        high = GROUND_Y - gap // 2 - 36
        gap_y = random.randint(low, high) if high > low else (low + high) // 2
        self.pipes.append(Pipe(WIDTH + 20 if x is None else x, gap_y, gap))

    @property
    def speed(self):
        return min(MAX_SPEED, BASE_SPEED + self.score * 5)

    def flap(self):
        if self.state == "ready":
            self.state = "playing"
            self.bird.flap()
        elif self.state == "playing":
            self.bird.flap()
        else:
            self.reset()

    def finish(self, state):
        self.state = state
        self.best = max(self.best, self.score)

    def update(self, dt):
        dt = min(dt, 0.05)
        if self.state == "ready":
            self.bird.y = 220 + math.sin(pygame.time.get_ticks() / 260) * 8
            return
        if self.state != "playing":
            return

        speed = self.speed
        self.scroll += speed * dt
        self.bird.update(dt)

        self.spawn_timer -= dt
        if self.spawn_timer <= 0.0:
            self.add_pipe()
            self.spawn_timer = max(0.85, 1.55 - self.score * 0.022)

        for pipe in self.pipes:
            pipe.x -= speed * dt
            if not pipe.scored and pipe.x + PIPE_W < BIRD_X:
                pipe.scored = True
                self.score += 1
                self.best = max(self.best, self.score)
        self.pipes = [p for p in self.pipes if p.x + PIPE_W > -20]

        if self.score >= WIN_SCORE:
            self.finish("win")
            return
        if self.bird.y + BIRD_R >= GROUND_Y:
            self.bird.y = GROUND_Y - BIRD_R
            self.finish("gameover")
            return

        bx, by = BIRD_X, self.bird.y
        for pipe in self.pipes:
            top, bottom = pipe.rects()
            cap_top = pygame.Rect(int(pipe.x) - 5, top.bottom - 8, PIPE_W + 10, 8)
            cap_bottom = pygame.Rect(int(pipe.x) - 5, bottom.y, PIPE_W + 10, 8)
            if hits_rect(bx, by, BIRD_R, cap_top) or hits_rect(bx, by, BIRD_R, cap_bottom):
                self.finish("gameover")
                return
            if hits_rect(bx, by, BIRD_R, top) or hits_rect(bx, by, BIRD_R, bottom):
                self.finish("gameover")
                return

    def draw_sky(self, screen):
        for y in range(HUD_H, GROUND_Y, 3):
            t = (y - HUD_H) / max(1, GROUND_Y - HUD_H)
            color = tuple(int(SKY_TOP[i] * (1 - t) + SKY_BOTTOM[i] * t) for i in range(3))
            pygame.draw.rect(screen, color, (0, y, WIDTH, 3))
        pygame.draw.circle(screen, (255, 205, 110), (WIDTH - 78, 128), 34)
        pygame.draw.circle(screen, (255, 230, 150), (WIDTH - 78, 128), 22)

    def draw_cloud(self, screen, x, y, scale):
        x = x % (WIDTH + 180) - 90
        color = (235, 235, 255)
        pygame.draw.rect(screen, color, (x, y + 8 * scale, 54 * scale, 12 * scale))
        pygame.draw.rect(screen, color, (x + 10 * scale, y, 30 * scale, 20 * scale))
        pygame.draw.rect(screen, color, (x + 32 * scale, y + 5 * scale, 24 * scale, 15 * scale))

    def draw_pipes(self, screen):
        for pipe in self.pipes:
            top, bottom = pipe.rects()
            for rect in (top, bottom):
                pygame.draw.rect(screen, PIPE_DARK, rect)
                pygame.draw.rect(screen, PIPE, rect.inflate(-4, 0))
                pygame.draw.line(screen, (150, 255, 190), (rect.x + 5, rect.y), (rect.x + 5, rect.bottom))
            cap_top = pygame.Rect(int(pipe.x) - 5, top.bottom - 8, PIPE_W + 10, 8)
            cap_bottom = pygame.Rect(int(pipe.x) - 5, bottom.y, PIPE_W + 10, 8)
            for cap in (cap_top, cap_bottom):
                pygame.draw.rect(screen, PIPE_DARK, cap)
                pygame.draw.rect(screen, PIPE, cap.inflate(-3, -2))

    def draw_ground(self, screen):
        pygame.draw.rect(screen, GROUND, (0, GROUND_Y, WIDTH, HINT_Y - GROUND_Y))
        pygame.draw.rect(screen, GROUND_TOP, (0, GROUND_Y, WIDTH, 5))
        offset = int(self.scroll) % 40
        for x in range(-40, WIDTH + 40, 40):
            pygame.draw.rect(screen, (70, 96, 72), (x - offset, GROUND_Y + 12, 22, 5))
            pygame.draw.rect(screen, (32, 50, 40), (x - offset + 10, GROUND_Y + 28, 18, 4))

    def draw_bird(self, screen):
        cx, cy = BIRD_X, int(self.bird.y)
        pygame.draw.circle(screen, (20, 24, 50), (cx + 2, cy + 2), BIRD_R + 2)
        pygame.draw.circle(screen, YELLOW, (cx, cy), BIRD_R)
        pygame.draw.circle(screen, ORANGE, (cx - 4, cy + 5), BIRD_R - 6)
        wing_shift = -4 if self.state == "playing" and self.bird.vy < 0 else 3
        pygame.draw.polygon(screen, (255, 245, 170), [
            (cx - 10, cy + wing_shift),
            (cx + 2, cy - 2 + wing_shift),
            (cx - 8, cy + 7 + wing_shift),
        ])
        pygame.draw.circle(screen, WHITE, (cx + 6, cy - 5), 5)
        pygame.draw.circle(screen, (20, 24, 50), (cx + 8, cy - 5), 2)
        pygame.draw.polygon(screen, ORANGE, [(cx + 12, cy + 1), (cx + 21, cy + 4), (cx + 12, cy + 7)])

    def draw_hud(self, screen):
        pygame.draw.rect(screen, (10, 14, 38), (0, 0, WIDTH, HUD_H))
        screen.blit(self.font.render(f"BEST {self.best}", True, (180, 200, 240)), (14, 11))
        score_text = self.big.render(str(self.score), True, WHITE)
        screen.blit(score_text, score_text.get_rect(center=(WIDTH // 2, HUD_H // 2)))
        screen.blit(self.font.render(f"{int(self.speed)} px/s", True, (150, 255, 190)), (WIDTH - 112, 11))

    def draw_hint(self, screen):
        pygame.draw.rect(screen, (8, 12, 30), (HINT_Y, 0, WIDTH, HEIGHT - HINT_Y))
        hint = "SPACE / CLICK: flap   •   R/N: restart   •   ESC: exit"
        screen.blit(self.small.render(hint, True, (170, 185, 220)), (14, HINT_Y + 12))

    def draw_overlay(self, screen):
        if self.state == "playing":
            return
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 160))
        screen.blit(shade, (0, 0))
        panel = pygame.Rect(52, 190, WIDTH - 104, 190)
        pygame.draw.rect(screen, (16, 20, 50), panel)
        pygame.draw.rect(screen, YELLOW if self.state in ("ready", "win") else ORANGE, panel, 2)

        if self.state == "ready":
            title, color = "FLAPPY", YELLOW
            lines = ["SPACE / CLICK — взмах", "Очки: 0   •   Рекорд: %d" % self.best, "Press R to play again"]
        elif self.state == "win":
            title, color = "ПОБЕДА!", YELLOW
            lines = [f"Вы прошли {WIN_SCORE} труб!", f"Счёт: {self.score}   •   Рекорд: {self.best}", "Press R to play again"]
        else:
            title, color = "ИГРА ОКОНЧЕНА", ORANGE
            lines = [f"Счёт: {self.score}   •   Рекорд: {self.best}", "Столкновение с землёй или трубой", "Press R to play again"]

        title_surf = self.big.render(title, True, color)
        screen.blit(title_surf, title_surf.get_rect(center=(panel.centerx, panel.y + 38)))
        for i, text in enumerate(lines):
            surf = self.font.render(text, True, WHITE if i < 2 else (255, 220, 120))
            screen.blit(surf, surf.get_rect(center=(panel.centerx, panel.y + 88 + i * 32)))

    def draw(self, screen):
        self.draw_sky(screen)
        self.draw_cloud(screen, 60 - self.scroll * 0.18, 92, 1)
        self.draw_cloud(screen, 300 - self.scroll * 0.28, 180, 1)
        self.draw_cloud(screen, 430 - self.scroll * 0.12, 70, 1)
        self.draw_pipes(screen)
        self.draw_ground(screen)
        self.draw_bird(screen)
        self.draw_hud(screen)
        self.draw_hint(screen)
        self.draw_overlay(screen)


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("PixelVault — Flappy")
    clock = pygame.time.Clock()
    game = FlappyGame()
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
                elif event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                    game.flap()
            elif event.type == pygame.MOUSEBUTTONDOWN:
                game.flap()
        if not running:
            break
        game.update(dt)
        game.draw(screen)
        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
