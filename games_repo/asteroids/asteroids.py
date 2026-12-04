# Asteroids - PixelVault edition (Pygame)
# Left/Right or A-D: turn | Up/W: thrust | Space: fire | Shift: warp | R: restart | Esc: exit
import math
import random
import sys

import pygame

WIDTH, HEIGHT = 640, 480
FPS = 60
TOP_BAR, BOTTOM_BAR = 40, 28
PLAY_TOP, PLAY_BOTTOM = TOP_BAR, HEIGHT - BOTTOM_BAR
MAX_LEVEL = 5
START_LIVES = 3
TURN_SPEED = 3.6
THRUST = 265.0
DRAG = 0.92               # per second, exponential
MAX_SPEED = 370.0
BULLET_SPEED = 440.0
BULLET_LIFE = 1.1
INVULN_TIME = 2.0
WARP_COOLDOWN = 2.5

BG = (8, 10, 22)
BAR = (18, 21, 40)
TEXT = (235, 238, 255)
MUTED = (148, 156, 198)
SHIP_COLOR = (105, 225, 255)
FLAME_COLOR = (255, 170, 80)
ASTER_COLOR = (170, 180, 205)
SCORE_BY_SIZE = {3: 20, 2: 50, 1: 100}


def wrap(value, low, high):
    span = high - low
    return low + (value - low) % span


class Bullet:
    def __init__(self, x, y, vx, vy):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.life = BULLET_LIFE

    def update(self, dt):
        self.x = wrap(self.x + self.vx * dt, 0, WIDTH)
        self.y = wrap(self.y + self.vy * dt, PLAY_TOP, PLAY_BOTTOM)
        self.life -= dt

    def draw(self, screen):
        pygame.draw.circle(screen, (255, 240, 160), (int(self.x), int(self.y)), 3)


class Asteroid:
    def __init__(self, x, y, size, level, vx=None, vy=None):
        self.size = size
        self.level = level
        self.r = {3: 42, 2: 23, 1: 12}[size]
        self.x, self.y = wrap(x, 0, WIDTH), wrap(y, PLAY_TOP, PLAY_BOTTOM)
        base = {3: 52, 2: 85, 1: 125}[size] * (1 + 0.08 * (level - 1))
        if vx is None:
            angle = random.uniform(0, math.tau)
            speed = base * random.uniform(0.8, 1.25)
            vx, vy = math.cos(angle) * speed, math.sin(angle) * speed
        self.vx, self.vy = vx, vy
        self.angle = random.uniform(0, math.tau)
        self.spin = random.uniform(-1.4, 1.4)
        self.verts = [(i * math.tau / 9, random.uniform(0.72, 1.12)) for i in range(9)]

    def update(self, dt):
        self.x = wrap(self.x + self.vx * dt, 0, WIDTH)
        self.y = wrap(self.y + self.vy * dt, PLAY_TOP, PLAY_BOTTOM)
        self.angle += self.spin * dt

    def split(self):
        if self.size == 1:
            return []
        children = []
        base_angle = math.atan2(self.vy, self.vx)
        speed = math.hypot(self.vx, self.vy) * 1.35
        for sign in (-1, 1):
            a = base_angle + sign * random.uniform(0.45, 1.0)
            children.append(Asteroid(self.x, self.y, self.size - 1, self.level,
                                     math.cos(a) * speed, math.sin(a) * speed))
        return children

    def _points(self, ox=0, oy=0):
        pts = []
        for offset, scale in self.verts:
            a = self.angle + offset
            pts.append((int(self.x + ox + math.cos(a) * self.r * scale),
                        int(self.y + oy + math.sin(a) * self.r * scale)))
        return pts

    def draw(self, screen):
        shifts = [(0, 0)]
        if self.x < self.r:
            shifts.append((WIDTH, 0))
        if self.x > WIDTH - self.r:
            shifts.append((-WIDTH, 0))
        if self.y < PLAY_TOP + self.r:
            shifts.append((0, PLAY_BOTTOM - PLAY_TOP))
        if self.y > PLAY_BOTTOM - self.r:
            shifts.append((0, PLAY_TOP - PLAY_BOTTOM))
        for ox, oy in shifts:
            pts = self._points(ox, oy)
            pygame.draw.polygon(screen, (45, 52, 74), pts)
            pygame.draw.polygon(screen, ASTER_COLOR, pts, 2)


class Spark:
    def __init__(self, x, y):
        self.x, self.y = x, y
        a = random.uniform(0, math.tau)
        s = random.uniform(30, 150)
        self.vx, self.vy = math.cos(a) * s, math.sin(a) * s
        self.life = random.uniform(0.2, 0.5)

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt

    def draw(self, screen):
        if self.life > 0:
            pygame.draw.rect(screen, (255, 190, 120), (int(self.x), int(self.y), 2, 2))


class AsteroidsGame:
    def __init__(self):
        self.reset()

    def reset(self):
        self.score = 0
        self.lives = START_LIVES
        self.level = 1
        self.game_over = False
        self.won = False
        self.banner = ""
        self.banner_timer = 0.0
        self.x, self.y = WIDTH / 2, (PLAY_TOP + PLAY_BOTTOM) / 2
        self.vx, self.vy = 0.0, 0.0
        self.angle = 0.0
        self.invuln = INVULN_TIME
        self.warp_timer = 0.0
        self.thrusting = False
        self.bullets = []
        self.sparks = []
        self.asteroids = []
        for _ in range(4):
            self.asteroids.append(self.spawn_large())

    def spawn_large(self):
        for _ in range(30):
            x = random.uniform(0, WIDTH)
            y = random.uniform(PLAY_TOP + 30, PLAY_BOTTOM - 30)
            if math.hypot(x - self.x, y - self.y) > 130:
                return Asteroid(x, y, 3, self.level)
        return Asteroid(WIDTH - 60, PLAY_TOP + 60, 3, self.level)

    def turn(self, direction, dt):
        self.angle += direction * TURN_SPEED * dt

    def fire(self):
        if self.game_over or self.won or len(self.bullets) >= 5:
            return
        fx, fy = math.sin(self.angle), -math.cos(self.angle)
        self.bullets.append(Bullet(
            wrap(self.x + fx * 17, 0, WIDTH), wrap(self.y + fy * 17, PLAY_TOP, PLAY_BOTTOM),
            fx * BULLET_SPEED + self.vx * 0.4, fy * BULLET_SPEED + self.vy * 0.4))

    def warp(self):
        if self.game_over or self.won or self.warp_timer > 0:
            return
        for _ in range(30):
            x = random.uniform(40, WIDTH - 40)
            y = random.uniform(PLAY_TOP + 40, PLAY_BOTTOM - 40)
            if all(math.hypot(x - a.x, y - a.y) > a.r + 45 for a in self.asteroids):
                self.x, self.y = x, y
                self.vx = self.vy = 0.0
                self.invuln = 1.2
                self.warp_timer = WARP_COOLDOWN
                return
        self.warp_timer = 0.6

    def hit_ship(self):
        if self.invuln > 0:
            return
        for _ in range(28):
            self.sparks.append(Spark(self.x, self.y))
        self.lives -= 1
        if self.lives <= 0:
            self.game_over = True
        else:
            self.x, self.y = WIDTH / 2, (PLAY_TOP + PLAY_BOTTOM) / 2
            self.vx = self.vy = 0.0
            self.invuln = INVULN_TIME

    def next_level(self):
        self.score += 100 * self.level
        if self.level >= MAX_LEVEL:
            self.won = True
            return
        self.level += 1
        for _ in range(3 + self.level):
            self.asteroids.append(self.spawn_large())
        self.banner = "LEVEL %d!" % self.level
        self.banner_timer = 1.4

    def update(self, dt, thrust):
        self.thrusting = thrust and not (self.game_over or self.won)
        self.invuln = max(0.0, self.invuln - dt)
        self.warp_timer = max(0.0, self.warp_timer - dt)
        if self.banner_timer > 0:
            self.banner_timer = max(0.0, self.banner_timer - dt)
        for s in self.sparks[:]:
            s.update(dt)
            if s.life <= 0:
                self.sparks.remove(s)
        if self.game_over or self.won:
            return

        if self.thrusting:
            self.vx += math.sin(self.angle) * THRUST * dt
            self.vy -= math.cos(self.angle) * THRUST * dt
        drag = DRAG ** dt
        self.vx *= drag
        self.vy *= drag
        speed = math.hypot(self.vx, self.vy)
        if speed > MAX_SPEED:
            self.vx = self.vx / speed * MAX_SPEED
            self.vy = self.vy / speed * MAX_SPEED
        self.x = wrap(self.x + self.vx * dt, 0, WIDTH)
        self.y = wrap(self.y + self.vy * dt, PLAY_TOP, PLAY_BOTTOM)

        for bullet in self.bullets[:]:
            bullet.update(dt)
            if bullet.life <= 0:
                self.bullets.remove(bullet)
                continue
            for rock in self.asteroids[:]:
                if (bullet.x - rock.x) ** 2 + (bullet.y - rock.y) ** 2 <= (rock.r + 3) ** 2:
                    self.score += SCORE_BY_SIZE[rock.size]
                    self.asteroids.remove(rock)
                    self.bullets.remove(bullet)
                    self.asteroids.extend(rock.split())
                    for _ in range(6):
                        self.sparks.append(Spark(rock.x, rock.y))
                    break

        for rock in self.asteroids[:]:
            rock.update(dt)
            # Toroidal distance so collisions work across the screen edges.
            dx = abs(self.x - rock.x)
            dy = abs(self.y - rock.y)
            dx = min(dx, WIDTH - dx)
            dy = min(dy, PLAY_BOTTOM - PLAY_TOP - dy)
            if dx * dx + dy * dy <= (rock.r + 10) ** 2:
                self.hit_ship()
                break

        if not self.asteroids and not self.game_over:
            self.next_level()


def ship_points(x, y, angle, flick=0.0):
    fx, fy = math.sin(angle), -math.cos(angle)
    rx, ry = math.cos(angle), math.sin(angle)
    nose = (x + fx * 16, y + fy * 16)
    left = (x - fx * 10 - rx * 9, y - fy * 10 - ry * 9)
    right = (x - fx * 10 + rx * 9, y - fy * 10 + ry * 9)
    tail = (x - fx * 10, y - fy * 10)
    return nose, right, left, tail, (fx, fy), (rx, ry), flick


def draw_ship(screen, game):
    if game.game_over or (game.invuln > 0 and int(game.invuln * 12) % 2 == 0):
        return
    nose, right, left, tail, (fx, fy), (rx, ry), flick = ship_points(
        game.x, game.y, game.angle, random.uniform(4, 10) if game.thrusting else 0)
    if game.thrusting:
        tip = (tail[0] - fx * flick, tail[1] - fy * flick)
        pygame.draw.polygon(screen, FLAME_COLOR,
                            [(tail[0] - rx * 5, tail[1] - ry * 5), tip,
                             (tail[0] + rx * 5, tail[1] + ry * 5)])
    pygame.draw.polygon(screen, (20, 45, 70), (nose, right, left))
    pygame.draw.polygon(screen, SHIP_COLOR, (nose, right, left), 2)


def center_text(screen, font, text, color, cx, cy):
    surf = font.render(text, True, color)
    screen.blit(surf, (cx - surf.get_width() // 2, cy - surf.get_height() // 2))


def draw(screen, game, fonts):
    big, mid, small, hint_font = fonts
    screen.fill(BG)
    for y in range(TOP_BAR + 18, PLAY_BOTTOM, 52):
        for x in range(20, WIDTH, 68):
            pygame.draw.rect(screen, (20, 24, 45), (x, y, 2, 2))
    for rock in game.asteroids:
        rock.draw(screen)
    for bullet in game.bullets:
        bullet.draw(screen)
    for spark in game.sparks:
        spark.draw(screen)
    draw_ship(screen, game)

    pygame.draw.rect(screen, BAR, (0, 0, WIDTH, TOP_BAR))
    hud = "SCORE %d    LIVES %d    LEVEL %d/%d    ROCKS %d" % (
        game.score, max(0, game.lives), game.level, MAX_LEVEL, len(game.asteroids))
    center_text(screen, small, hud, TEXT, WIDTH // 2, TOP_BAR // 2)
    pygame.draw.rect(screen, BAR, (0, PLAY_BOTTOM, WIDTH, BOTTOM_BAR))
    center_text(screen, hint_font,
                "A-D/Arrows: turn | W/Up: thrust | Space: fire | Shift: warp | R: restart | Esc: exit",
                MUTED, WIDTH // 2, PLAY_BOTTOM + BOTTOM_BAR // 2)

    if game.banner_timer > 0 and not game.won and not game.game_over:
        center_text(screen, mid, game.banner, (255, 220, 100), WIDTH // 2, HEIGHT // 2)
    if game.won or game.game_over:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((5, 6, 16, 200))
        screen.blit(overlay, (0, 0))
        title = "SECTOR CLEARED!" if game.won else "GAME OVER"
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
    pygame.display.set_caption("Asteroids - PixelVault")
    clock = pygame.time.Clock()
    fonts = (pygame.font.Font(None, 44), pygame.font.Font(None, 32),
             pygame.font.Font(None, 18), pygame.font.Font(None, 16))
    game = AsteroidsGame()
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
                    game.fire()
                elif event.key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
                    game.warp()
        keys = pygame.key.get_pressed()
        turn = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
        if turn:
            game.turn(turn, dt)
        game.update(dt, keys[pygame.K_UP] or keys[pygame.K_w])
        draw(screen, game, fonts)
        pygame.display.flip()


if __name__ == "__main__":
    main()
