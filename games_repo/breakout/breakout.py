# Brick Breaker - PixelVault edition (Pygame)
# Mouse / Arrows / A-D: paddle | Space / click: launch | R: restart | Esc: exit
import math
import random
import sys

import pygame

WIDTH, HEIGHT = 640, 480
FPS = 60
TOP_BAR, BOTTOM_BAR = 40, 28
PLAY_TOP, PLAY_BOTTOM = TOP_BAR, HEIGHT - BOTTOM_BAR
PADDLE_W, PADDLE_H = 96, 12
PADDLE_Y = 434
BALL_R = 6
COLS, ROWS = 10, 6
BRICK_W, BRICK_H, BRICK_GAP = 54, 18, 4
BRICK_LEFT = (WIDTH - (COLS * BRICK_W + (COLS - 1) * BRICK_GAP)) // 2
BRICK_TOP = 64
MAX_LEVEL = 5
START_LIVES = 3

ROW_COLORS = [
    (255, 96, 120), (255, 150, 80), (255, 215, 90),
    (110, 225, 130), (90, 200, 255), (185, 130, 255),
]
BG = (12, 14, 28)
BAR = (20, 23, 44)
TEXT = (235, 238, 255)
MUTED = (150, 158, 200)
ACCENT = (90, 220, 255)


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


class Brick:
    def __init__(self, x, y, row, hp):
        self.rect = pygame.Rect(x, y, BRICK_W, BRICK_H)
        self.row = row
        self.hp = hp
        self.max_hp = hp

    def draw(self, screen):
        base = ROW_COLORS[self.row]
        pygame.draw.rect(screen, base, self.rect, border_radius=3)
        pygame.draw.rect(screen, tuple(min(255, c + 55) for c in base),
                         (self.rect.x + 2, self.rect.y + 2, self.rect.w - 4, 3))
        if self.max_hp > 1:
            pygame.draw.rect(screen, (255, 255, 255), self.rect, 2, border_radius=3)
            if self.hp == 1:
                pygame.draw.line(screen, BG, (self.rect.x + 3, self.rect.y + BRICK_H // 2),
                                 (self.rect.right - 3, self.rect.y + BRICK_H // 2), 2)


class Spark:
    def __init__(self, x, y, color):
        angle = random.uniform(0, math.tau)
        speed = random.uniform(40, 150)
        self.x, self.y = x, y
        self.vx, self.vy = math.cos(angle) * speed, math.sin(angle) * speed
        self.life = random.uniform(0.25, 0.55)
        self.max_life = self.life
        self.color = color
        self.size = random.randint(2, 4)

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 220 * dt
        self.life -= dt

    def draw(self, screen):
        alpha = clamp(self.life / self.max_life, 0, 1)
        pygame.draw.rect(screen, tuple(int(c * alpha) for c in self.color),
                         (int(self.x), int(self.y), self.size, self.size))


class Breakout:
    def __init__(self):
        self.reset()

    def reset(self):
        self.score = 0
        self.lives = START_LIVES
        self.level = 1
        self.won = False
        self.game_over = False
        self.banner = ""
        self.banner_timer = 0.0
        self.sparks = []
        self.paddle_x = WIDTH / 2 - PADDLE_W / 2
        self.build_level()
        self.attach_ball()

    def build_level(self):
        self.bricks = []
        for row in range(ROWS):
            for col in range(COLS):
                hp = 2 if self.level >= 2 and (row + col + self.level) % 7 == 0 else 1
                x = BRICK_LEFT + col * (BRICK_W + BRICK_GAP)
                y = BRICK_TOP + row * (BRICK_H + BRICK_GAP)
                self.bricks.append(Brick(x, y, row, hp))

    def attach_ball(self):
        self.waiting = True
        self.wait_timer = 1.2
        self.ball_x = self.paddle_x + PADDLE_W / 2
        self.ball_y = PADDLE_Y - BALL_R - 2
        self.vx = self.vy = 0.0

    def launch(self):
        if not self.waiting or self.won or self.game_over:
            return
        speed = 305 + (self.level - 1) * 38
        angle = random.uniform(0.32, 0.72)
        direction = random.choice((-1, 1))
        self.vx = speed * math.cos(angle) * direction
        self.vy = -speed * math.sin(angle)
        self.waiting = False

    def set_paddle(self, pixel_x):
        self.paddle_x = clamp(pixel_x - PADDLE_W / 2, 0, WIDTH - PADDLE_W)
        if self.waiting:
            self.ball_x = self.paddle_x + PADDLE_W / 2

    def move_paddle(self, direction, dt):
        self.set_paddle(self.paddle_x + PADDLE_W / 2 + direction * 480 * dt)

    def add_sparks(self, x, y, color, count=8):
        for _ in range(count):
            self.sparks.append(Spark(x, y, color))

    def lose_life(self):
        self.lives -= 1
        if self.lives <= 0:
            self.game_over = True
        else:
            self.attach_ball()

    def clear_level(self):
        self.add_sparks(self.ball_x, self.ball_y, ACCENT, 24)
        if self.level >= MAX_LEVEL:
            self.won = True
            return
        self.level += 1
        self.score += 100
        self.build_level()
        self.attach_ball()
        self.banner = "LEVEL %d!" % self.level
        self.banner_timer = 1.3

    def _step(self, dt):
        old_x, old_y = self.ball_x, self.ball_y
        self.ball_x += self.vx * dt
        self.ball_y += self.vy * dt

        if self.ball_x - BALL_R < 0:
            self.ball_x = BALL_R
            self.vx = abs(self.vx)
        elif self.ball_x + BALL_R > WIDTH:
            self.ball_x = WIDTH - BALL_R
            self.vx = -abs(self.vx)
        if self.ball_y - BALL_R < PLAY_TOP + 4:
            self.ball_y = PLAY_TOP + 4 + BALL_R
            self.vy = abs(self.vy)

        ball_rect = pygame.Rect(self.ball_x - BALL_R, self.ball_y - BALL_R,
                                2 * BALL_R, 2 * BALL_R)
        # Paddle bounce: the hit offset steers the ball.
        if (self.vy > 0 and ball_rect.bottom >= PADDLE_Y
                and ball_rect.top <= PADDLE_Y + PADDLE_H
                and ball_rect.right >= self.paddle_x
                and ball_rect.left <= self.paddle_x + PADDLE_W):
            self.ball_y = PADDLE_Y - BALL_R
            offset = clamp((self.ball_x - (self.paddle_x + PADDLE_W / 2))
                           / (PADDLE_W / 2), -1, 1)
            speed = clamp(math.hypot(self.vx, self.vy) * 1.025, 305 + (self.level - 1) * 38, 590)
            angle = offset * 1.05
            self.vx = speed * math.sin(angle)
            self.vy = -speed * math.cos(angle)

        # One brick per substep keeps the reflection predictable.
        for brick in self.bricks:
            if not ball_rect.colliderect(brick.rect):
                continue
            if (old_x + BALL_R <= brick.rect.left
                    or old_x - BALL_R >= brick.rect.right):
                self.vx = -self.vx
                self.ball_x = old_x
            else:
                self.vy = -self.vy
                self.ball_y = old_y
            brick.hp -= 1
            self.score += 5
            color = ROW_COLORS[brick.row]
            self.add_sparks(brick.rect.centerx, brick.rect.centery, color)
            if brick.hp <= 0:
                self.bricks.remove(brick)
                self.score += 15 * (ROWS - brick.row)
            break

        if self.ball_y - BALL_R > PLAY_BOTTOM:
            self.lose_life()

    def update(self, dt):
        if self.won or self.game_over:
            return
        if self.banner_timer > 0:
            self.banner_timer = max(0.0, self.banner_timer - dt)
        for s in self.sparks[:]:
            s.update(dt)
            if s.life <= 0:
                self.sparks.remove(s)
        if self.waiting:
            self.ball_x = self.paddle_x + PADDLE_W / 2
            self.wait_timer -= dt
            if self.wait_timer <= 0:
                self.launch()
            return
        steps = max(1, math.ceil(dt * 180))
        for _ in range(steps):
            self._step(dt / steps)
            if self.game_over or self.waiting:
                break
        if not self.bricks and not self.game_over:
            self.clear_level()


def center_text(screen, font, text, color, cx, cy):
    surf = font.render(text, True, color)
    screen.blit(surf, (cx - surf.get_width() // 2, cy - surf.get_height() // 2))


def draw(screen, game, fonts):
    big, mid, small = fonts
    screen.fill(BG)
    for y in range(PLAY_TOP, PLAY_BOTTOM, 32):
        pygame.draw.line(screen, (17, 20, 38), (0, y), (WIDTH, y))

    for brick in game.bricks:
        brick.draw(screen)
    for spark in game.sparks:
        spark.draw(screen)

    pygame.draw.rect(screen, (30, 90, 130),
                     (int(game.paddle_x) - 3, PADDLE_Y - 3, PADDLE_W + 6, PADDLE_H + 6),
                     border_radius=7)
    pygame.draw.rect(screen, ACCENT,
                     (int(game.paddle_x), PADDLE_Y, PADDLE_W, PADDLE_H), border_radius=5)
    if not game.game_over and not game.won:
        pygame.draw.circle(screen, (255, 245, 180),
                           (int(game.ball_x), int(game.ball_y)), BALL_R)
        pygame.draw.circle(screen, (255, 255, 255),
                           (int(game.ball_x), int(game.ball_y)), 2)

    pygame.draw.rect(screen, BAR, (0, 0, WIDTH, TOP_BAR))
    hud = "SCORE %d    LIVES %d    LEVEL %d/%d    BRICKS %d" % (
        game.score, max(0, game.lives), game.level, MAX_LEVEL, len(game.bricks))
    center_text(screen, small, hud, TEXT, WIDTH // 2, TOP_BAR // 2)

    pygame.draw.rect(screen, BAR, (0, HEIGHT - BOTTOM_BAR, WIDTH, BOTTOM_BAR))
    center_text(screen, small,
                "Mouse / Arrows / A-D: move   |   Space / click: launch   |   R: restart   |   Esc: exit",
                MUTED, WIDTH // 2, HEIGHT - BOTTOM_BAR // 2)

    if game.banner_timer > 0 and not game.won and not game.game_over:
        center_text(screen, mid, game.banner, (255, 220, 100), WIDTH // 2, HEIGHT // 2)
    elif game.waiting and not game.won and not game.game_over:
        center_text(screen, small, "Space / click to launch", MUTED, WIDTH // 2, HEIGHT // 2 + 30)

    if game.won or game.game_over:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((5, 6, 16, 200))
        screen.blit(overlay, (0, 0))
        title = "ALL LEVELS CLEARED!" if game.won else "GAME OVER"
        color = (90, 240, 170) if game.won else (255, 110, 130)
        center_text(screen, big, title, color, WIDTH // 2, HEIGHT // 2 - 40)
        center_text(screen, mid, "SCORE %d  |  LEVEL %d" % (game.score, game.level),
                    TEXT, WIDTH // 2, HEIGHT // 2 + 8)
        center_text(screen, mid, "Press R to play again", MUTED, WIDTH // 2, HEIGHT // 2 + 52)


def quit_game():
    pygame.quit()
    sys.exit()


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Brick Breaker - PixelVault")
    clock = pygame.time.Clock()
    fonts = (pygame.font.Font(None, 44), pygame.font.Font(None, 32), pygame.font.Font(None, 18))
    game = Breakout()
    while True:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                quit_game()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    quit_game()
                elif event.key in (pygame.K_r, pygame.K_n):
                    game.reset()
                elif event.key == pygame.K_SPACE:
                    game.launch()
            elif event.type == pygame.MOUSEBUTTONDOWN:
                game.launch()
            elif event.type == pygame.MOUSEMOTION:
                game.set_paddle(event.pos[0])
        keys = pygame.key.get_pressed()
        direction = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
        if direction:
            game.move_paddle(direction, dt)
        game.update(dt)
        draw(screen, game, fonts)
        pygame.display.flip()


if __name__ == "__main__":
    main()
