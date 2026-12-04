# Lunar Lander - PixelVault edition (Pygame)
# Left/Right or A-D: rotate | Up/W: thrust | R: restart | Esc: exit
import math
import random
import sys

import pygame

WIDTH, HEIGHT = 640, 480
FPS = 60
TOP_BAR, BOTTOM_BAR = 40, 28
PLAY_BOTTOM = HEIGHT - BOTTOM_BAR
MAX_LEVEL = 3
START_LIVES = 3
GRAVITY = 33.0
THRUST = 98.0
TURN_SPEED = 1.9
FUEL_BURN = 13.0
START_FUEL = 100.0
LANDER_R = 12

BG = (7, 10, 24)
BAR = (18, 21, 42)
TEXT = (235, 238, 255)
MUTED = (148, 156, 198)
SHIP_COLOR = (180, 225, 255)
GOOD = (90, 240, 170)
BAD = (255, 110, 130)
WARN = (255, 210, 100)


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


class Spark:
    def __init__(self, x, y, color):
        a = random.uniform(0, math.tau)
        s = random.uniform(30, 170)
        self.x, self.y = x, y
        self.vx, self.vy = math.cos(a) * s, math.sin(a) * s
        self.life = random.uniform(0.3, 0.8)
        self.color = color

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 60 * dt
        self.life -= dt

    def draw(self, screen):
        if self.life > 0:
            pygame.draw.rect(screen, self.color, (int(self.x), int(self.y), 3, 3))


class Lander:
    def __init__(self, x, y, vx=0.0, vy=0.0):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.angle = 0.0
        self.fuel = START_FUEL
        self.thrusting = False
        self.alive = True

    def turn(self, direction, dt):
        if self.alive:
            self.angle = clamp(self.angle + direction * TURN_SPEED * dt, -1.4, 1.4)

    def update(self, dt, thrust):
        self.thrusting = bool(thrust and self.alive and self.fuel > 0)
        gravity = GRAVITY + (self.land_level - 1) * 6
        self.vy += gravity * dt
        if self.thrusting:
            # Angle 0 points straight up; positive angle tilts to the right.
            self.vx += math.sin(self.angle) * THRUST * dt
            self.vy -= math.cos(self.angle) * THRUST * dt
            self.fuel = max(0.0, self.fuel - FUEL_BURN * dt)
        self.x += self.vx * dt
        self.y += self.vy * dt

    def draw(self, screen, flicker):
        if not self.alive:
            return
        fx, fy = math.sin(self.angle), -math.cos(self.angle)
        rx, ry = math.cos(self.angle), math.sin(self.angle)

        def pt(f, r):
            return (int(self.x + fx * f + rx * r), int(self.y + fy * f + ry * r))

        body = [pt(13, 0), pt(6, 8), pt(-8, 7), pt(-10, 0), pt(-8, -7), pt(6, -8)]
        pygame.draw.polygon(screen, (30, 60, 85), body)
        pygame.draw.polygon(screen, SHIP_COLOR, body, 2)
        pygame.draw.rect(screen, (120, 200, 255),
                         pygame.Rect(pt(5, -3)[0] - 2, pt(5, -3)[1] - 2, 5, 5))
        pygame.draw.line(screen, SHIP_COLOR, pt(-7, 6), pt(-13, 12), 2)
        pygame.draw.line(screen, SHIP_COLOR, pt(-7, -6), pt(-13, -12), 2)
        if self.thrusting:
            flame = [pt(-10, -4), pt(-10 - flicker, 0), pt(-10, 4)]
            pygame.draw.polygon(screen, WARN, flame)
            pygame.draw.polygon(screen, (255, 130, 70), [pt(-10, -2), pt(-10 - flicker * 0.6, 0), pt(-10, 2)])


class LanderGame:
    def __init__(self):
        self.reset()

    def reset(self):
        self.score = 0
        self.lives = START_LIVES
        self.level = 1
        self.landings = 0
        self.game_over = False
        self.won = False
        self.state = "playing"
        self.state_timer = 0.0
        self.banner = ""
        self.sparks = []
        self.make_terrain()
        self.spawn_lander()

    def spawn_lander(self):
        self.lander = Lander(WIDTH / 2, 74, random.uniform(-14, 14), 0)
        self.lander.land_level = self.level
        self.state = "playing"
        self.state_timer = 0.0

    def make_terrain(self):
        pad_width = max(40, 62 - (self.level - 1) * 10)
        control = {}
        for x in range(0, WIDTH + 1, 40):
            control[x] = random.uniform(318, 418)
        self.terrain = []
        for x in range(WIDTH):
            left = x // 40 * 40
            right = min(WIDTH, left + 40)
            t = (x - left) / max(1, right - left)
            self.terrain.append(control[left] * (1 - t) + control.get(right, control[left]) * t)

        first_center = random.randint(260, 380)
        second_center = random.choice([random.randint(70, 170), random.randint(470, 580)])
        self.pads = []
        for center in (first_center, second_center):
            left = max(8, center - pad_width // 2)
            right = min(WIDTH - 9, center + pad_width // 2)
            # Blend the terrain into the pad over a few pixels on each side.
            base = sum(self.terrain[left:right + 1]) / max(1, right - left + 1)
            pad_y = clamp(base, 330, 418)
            for x in range(max(0, left - 8), min(WIDTH, right + 9)):
                self.terrain[x] = pad_y
            self.pads.append((left, right, pad_y))

    def ground_y(self, x):
        idx = clamp(int(x), 0, WIDTH - 1)
        return self.terrain[idx]

    def turn(self, direction, dt):
        self.lander.turn(direction, dt)

    def burst(self, color, count=32):
        for _ in range(count):
            self.sparks.append(Spark(self.lander.x, self.lander.y, color))

    def crash(self, reason):
        self.lander.alive = False
        self.lives -= 1
        self.state = "crashing"
        self.state_timer = 1.5
        self.banner = reason
        self.burst(BAD, 36)

    def land(self, pad):
        left, right, pad_y = pad
        l = self.lander
        precision = 100 if abs(l.vy) < 16 and abs(l.vx) < 9 else 0
        gained = 100 + int(l.fuel * 4) + int((pad_y - 330) * 0.2) + precision + self.level * 50
        self.score += gained
        self.landings += 1
        self.lander.alive = False
        self.state = "landed"
        self.state_timer = 1.6
        self.banner = "LANDED! +%d" % gained
        for _ in range(16):
            self.sparks.append(Spark(l.x, l.y, GOOD))

    def update(self, dt, thrust):
        for s in self.sparks[:]:
            s.update(dt)
            if s.life <= 0:
                self.sparks.remove(s)
        if self.state != "playing":
            self.state_timer -= dt
            if self.state_timer <= 0:
                if self.state == "landed":
                    if self.level >= MAX_LEVEL:
                        self.won = True
                        return
                    self.level += 1
                    self.make_terrain()
                    self.spawn_lander()
                elif self.state == "crashing":
                    if self.lives <= 0:
                        self.game_over = True
                    else:
                        self.make_terrain()
                        self.spawn_lander()
            return
        if self.game_over or self.won:
            return

        l = self.lander
        l.update(dt, thrust)
        if l.x < 8 or l.x > WIDTH - 8 or l.y < 40:
            self.crash("LOST IN SPACE")
            return
        ground = self.ground_y(l.x)
        if l.y + LANDER_R < ground:
            return

        l.y = ground - LANDER_R
        max_vy = max(28, 46 - (self.level - 1) * 5)
        max_vx = max(14, 26 - (self.level - 1) * 4)
        max_angle = max(0.12, 0.24 - (self.level - 1) * 0.04)
        on_pad = any(left + 12 <= l.x <= right - 12 for left, right, _ in self.pads)
        if on_pad and abs(l.vy) <= max_vy and abs(l.vx) <= max_vx and abs(l.angle) <= max_angle:
            self.land(next(p for p in self.pads if p[0] + 12 <= l.x <= p[1] - 12))
        elif l.fuel <= 0:
            self.crash("OUT OF FUEL")
        else:
            self.crash("CRASHED!")


def center_text(screen, font, text, color, cx, cy):
    surf = font.render(text, True, color)
    screen.blit(surf, (cx - surf.get_width() // 2, cy - surf.get_height() // 2))


def draw(screen, game, fonts):
    big, mid, small, hint_font = fonts
    screen.fill(BG)
    for i in range(70):
        x = (i * 139) % WIDTH
        y = TOP_BAR + (i * 71) % (PLAY_BOTTOM - TOP_BAR - 20)
        brightness = 60 + (i * 37) % 110
        pygame.draw.rect(screen, (brightness, brightness, brightness + 25), (x, y, 1, 1))
    terrain_points = [(0, PLAY_BOTTOM)] + [(x, int(y)) for x, y in enumerate(game.terrain)] + [
        (WIDTH - 1, PLAY_BOTTOM)]
    pygame.draw.polygon(screen, (43, 48, 72), terrain_points)
    pygame.draw.lines(screen, (150, 170, 215), False,
                      [(x, int(y)) for x, y in enumerate(game.terrain)], 2)
    for left, right, pad_y in game.pads:
        pygame.draw.line(screen, GOOD, (left, pad_y + 1), (right, pad_y + 1), 4)
        pygame.draw.rect(screen, GOOD, (left, pad_y - 3, 3, 3))
        pygame.draw.rect(screen, GOOD, (right - 2, pad_y - 3, 3, 3))

    for s in game.sparks:
        s.draw(screen)
    if not game.game_over:
        game.lander.draw(screen, random.uniform(6, 13))

    # Telemetry panel on the right, clear of the landing zone.
    l = game.lander
    altitude = max(0, int(game.ground_y(l.x) - l.y - LANDER_R))
    panel = pygame.Rect(474, TOP_BAR + 12, 156, 84)
    pygame.draw.rect(screen, (15, 19, 38), panel, border_radius=5)
    pygame.draw.rect(screen, (48, 56, 92), panel, 1, border_radius=5)
    screen.blit(hint_font.render("ALT %4d m" % altitude, True, TEXT), (484, panel.y + 8))
    screen.blit(hint_font.render("V-SPD %+5.1f" % l.vy, True,
                                 GOOD if abs(l.vy) < 46 else BAD), (484, panel.y + 28))
    screen.blit(hint_font.render("H-SPD %+5.1f" % l.vx, True,
                                 GOOD if abs(l.vx) < 26 else BAD), (484, panel.y + 48))
    pygame.draw.rect(screen, (50, 58, 90), (484, panel.y + 70, 120, 7))
    fuel_color = GOOD if l.fuel > 25 else (WARN if l.fuel > 8 else BAD)
    pygame.draw.rect(screen, fuel_color, (484, panel.y + 70, int(120 * l.fuel / START_FUEL), 7))

    pygame.draw.rect(screen, BAR, (0, 0, WIDTH, TOP_BAR))
    hud = "SCORE %d    LIVES %d    LANDINGS %d/%d    FUEL %d%%" % (
        game.score, max(0, game.lives), game.landings, MAX_LEVEL, int(l.fuel))
    center_text(screen, small, hud, TEXT, WIDTH // 2, TOP_BAR // 2)
    pygame.draw.rect(screen, BAR, (0, PLAY_BOTTOM, WIDTH, BOTTOM_BAR))
    center_text(screen, hint_font,
                "Arrows / A-D: rotate | Up / W: thrust | R: restart | Esc: exit",
                MUTED, WIDTH // 2, PLAY_BOTTOM + BOTTOM_BAR // 2)

    if game.state in ("landed", "crashing") and not (game.won or game.game_over):
        color = GOOD if game.state == "landed" else BAD
        center_text(screen, mid, game.banner, color, WIDTH // 2, HEIGHT // 2 - 40)

    if game.won or game.game_over:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((5, 6, 16, 205))
        screen.blit(overlay, (0, 0))
        title = "MISSION COMPLETE!" if game.won else "GAME OVER"
        color = GOOD if game.won else BAD
        center_text(screen, big, title, color, WIDTH // 2, HEIGHT // 2 - 40)
        center_text(screen, mid, "SCORE %d  |  LANDINGS %d/%d" % (
            game.score, game.landings, MAX_LEVEL), TEXT, WIDTH // 2, HEIGHT // 2 + 8)
        center_text(screen, mid, "Press R to play again", MUTED, WIDTH // 2, HEIGHT // 2 + 52)


def quit_game():
    pygame.quit()
    sys.exit()


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Lunar Lander - PixelVault")
    clock = pygame.time.Clock()
    fonts = (pygame.font.Font(None, 44), pygame.font.Font(None, 32),
             pygame.font.Font(None, 18), pygame.font.Font(None, 16))
    game = LanderGame()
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
        keys = pygame.key.get_pressed()
        direction = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
        if direction:
            game.turn(direction, dt)
        game.update(dt, keys[pygame.K_UP] or keys[pygame.K_w])
        draw(screen, game, fonts)
        pygame.display.flip()


if __name__ == "__main__":
    main()
