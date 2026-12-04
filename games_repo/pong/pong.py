# Pong - PixelVault edition (Pygame)
# Mouse or W/S / Up/Down: move your paddle | Space: serve | R: restart | Esc: quit
# First to 7 points wins.
import math
import random
import sys

import pygame

WIDTH, HEIGHT = 640, 480
FPS = 60
PAD_W, PAD_H = 12, 80
BALL = 12
MARGIN = 24
WIN_SCORE = 7
PLAYER_SPEED = 420.0     # pixels per second
AI_SPEED = 250.0
BALL_START = 320.0
BALL_MAX = 720.0

BG = (18, 20, 34)
TEXT = (235, 238, 255)
MUTED = (150, 156, 195)
PLAYER_COLOR = (110, 200, 255)
AI_COLOR = (255, 120, 160)
BALL_COLOR = (255, 240, 150)
GOOD = (52, 211, 153)


# ------------------------------------------------------------------ logic
def clamp(v, lo, hi):
    return max(lo, min(hi, v))


class Pong:
    PX = MARGIN                              # left paddle x
    AX = WIDTH - MARGIN - PAD_W              # right paddle x

    def __init__(self):
        self.reset()

    def reset(self):
        self.player_score = self.ai_score = 0
        self.py = self.ay = (HEIGHT - PAD_H) / 2
        self.over = None
        self.serve(1)

    def serve(self, direction):
        self.bx, self.by = WIDTH / 2, HEIGHT / 2
        angle = random.uniform(-0.45, 0.45)
        self.speed = BALL_START
        self.vx = direction * self.speed * math.cos(angle)
        self.vy = self.speed * math.sin(angle)
        self.waiting = True                  # ball is frozen until Space

    def move_player(self, direction, dt):
        self.py = clamp(self.py + direction * PLAYER_SPEED * dt, 0, HEIGHT - PAD_H)

    def set_player(self, y):
        self.py = clamp(y - PAD_H / 2, 0, HEIGHT - PAD_H)

    def _bounce(self, paddle_y, to_right):
        rel = clamp((self.by - (paddle_y + PAD_H / 2)) / (PAD_H / 2), -1, 1)
        angle = rel * 0.9
        self.speed = min(self.speed * 1.06, BALL_MAX)
        self.vx = (1 if to_right else -1) * self.speed * math.cos(angle)
        self.vy = self.speed * math.sin(angle)

    def update(self, dt):
        if self.over:
            return
        # computer paddle: follows the ball only when it comes its way
        target = self.by - PAD_H / 2 if self.vx > 0 else (HEIGHT - PAD_H) / 2
        step = AI_SPEED * dt
        self.ay = clamp(self.ay + clamp(target - self.ay, -step, step), 0, HEIGHT - PAD_H)
        if self.waiting:
            return

        self.bx += self.vx * dt
        self.by += self.vy * dt
        half = BALL / 2
        if self.by < half:
            self.by, self.vy = half, abs(self.vy)
        elif self.by > HEIGHT - half:
            self.by, self.vy = HEIGHT - half, -abs(self.vy)

        if self.vx < 0 and self.bx - half <= self.PX + PAD_W and self.bx > self.PX \
                and self.py - half <= self.by <= self.py + PAD_H + half:
            self.bx = self.PX + PAD_W + half
            self._bounce(self.py, True)
        elif self.vx > 0 and self.bx + half >= self.AX and self.bx < self.AX + PAD_W \
                and self.ay - half <= self.by <= self.ay + PAD_H + half:
            self.bx = self.AX - half
            self._bounce(self.ay, False)

        if self.bx < -BALL:
            self.ai_score += 1
            self._after_point(-1)
        elif self.bx > WIDTH + BALL:
            self.player_score += 1
            self._after_point(1)

    def _after_point(self, direction):
        if self.player_score >= WIN_SCORE:
            self.over = "You win!"
        elif self.ai_score >= WIN_SCORE:
            self.over = "Computer wins"
        self.serve(direction)


# ---------------------------------------------------------------- drawing
def center_text(screen, font, text, color, cx, cy):
    surf = font.render(text, True, color)
    screen.blit(surf, (cx - surf.get_width() // 2, cy - surf.get_height() // 2))


def draw(screen, game, fonts):
    big, mid, small = fonts
    screen.fill(BG)
    for y in range(0, HEIGHT, 28):
        pygame.draw.rect(screen, (50, 54, 90), (WIDTH // 2 - 2, y + 6, 4, 14))
    center_text(screen, big, str(game.player_score), PLAYER_COLOR, WIDTH // 2 - 70, 50)
    center_text(screen, big, str(game.ai_score), AI_COLOR, WIDTH // 2 + 70, 50)
    pygame.draw.rect(screen, PLAYER_COLOR, (Pong.PX, int(game.py), PAD_W, PAD_H), border_radius=4)
    pygame.draw.rect(screen, AI_COLOR, (Pong.AX, int(game.ay), PAD_W, PAD_H), border_radius=4)
    pygame.draw.rect(screen, BALL_COLOR, (int(game.bx - BALL / 2), int(game.by - BALL / 2), BALL, BALL), border_radius=3)

    if game.over:
        center_text(screen, mid, game.over, GOOD, WIDTH // 2, HEIGHT // 2 - 20)
        center_text(screen, small, "Press R to play again", MUTED, WIDTH // 2, HEIGHT // 2 + 14)
    elif game.waiting:
        center_text(screen, small, "Press SPACE to serve", MUTED, WIDTH // 2, HEIGHT - 40)
    center_text(screen, small, "First to %d wins   |   Esc: exit" % WIN_SCORE, (80, 86, 130), WIDTH // 2, HEIGHT - 16)


def quit_game():
    pygame.quit()
    sys.exit()


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Pong - PixelVault")
    clock = pygame.time.Clock()
    fonts = (pygame.font.Font(None, 72), pygame.font.Font(None, 40), pygame.font.Font(None, 24))
    game = Pong()
    while True:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                quit_game()
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    quit_game()
                elif e.key == pygame.K_r:
                    game.reset()
                elif e.key == pygame.K_SPACE:
                    if game.over:
                        game.reset()
                    game.waiting = False
            elif e.type == pygame.MOUSEMOTION:
                game.set_player(e.pos[1])
        keys = pygame.key.get_pressed()
        direction = (keys[pygame.K_DOWN] or keys[pygame.K_s]) - (keys[pygame.K_UP] or keys[pygame.K_w])
        if direction:
            game.move_player(direction, dt)
        game.update(dt)
        draw(screen, game, fonts)
        pygame.display.flip()


if __name__ == "__main__":
    main()
