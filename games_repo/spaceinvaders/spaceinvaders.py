# Space Invaders - PixelVault edition (Pygame)
# Arrows / A-D: move | Space: shoot | R: restart | Esc: exit
import math
import random
import sys

import pygame

WIDTH, HEIGHT = 640, 480
FPS = 60
TOP_BAR, BOTTOM_BAR = 40, 28
PLAY_BOTTOM = HEIGHT - BOTTOM_BAR
PLAYER_Y = 420
PLAYER_W, PLAYER_H = 32, 18
PLAYER_SPEED = 330.0
MAX_WAVE = 3
START_LIVES = 3
ALIEN_COLS, ALIEN_ROWS = 10, 5
ALIEN_SPACING_X = 48
FORMATION_X = (WIDTH - ((ALIEN_COLS - 1) * ALIEN_SPACING_X + 24)) // 2
FORMATION_Y = 72
ROW_SPACING = 32
SHIELD_Y = 366
SHIELD_COUNT = 4

BG = (9, 11, 24)
BAR = (19, 22, 42)
TEXT = (235, 238, 255)
MUTED = (148, 156, 198)
PLAYER_COLOR = (90, 225, 255)
ROW_COLORS = [(200, 130, 255), (130, 190, 255), (110, 235, 210), (180, 245, 120), (255, 205, 100)]
UFO_COLOR = (255, 120, 180)

# Pixel-art sprites: one character == one 3x3 pixel block.
SPRITES = {
    "a": [("..##..", ".####.", "##..##", "######", ".#..#.", "#....#"),
          ("..##..", ".####.", "##..##", "######", ".#..#.", ".#..#.")],
    "b": [("..##..", ".####.", ".####.", "##.##.", "######", ".#..#."),
          ("..##..", ".####.", ".####.", "##.##.", "######", "#.#..#")],
    "c": [("..##..", ".####.", "##.##.", "######", ".#..#.", "#....#"),
          ("..##..", ".####.", "##.##.", "######", ".#..#.", ".#..#.")],
}


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


class Alien:
    def __init__(self, col, row):
        kind = "a" if row == 0 else ("b" if row <= 2 else "c")
        self.kind = kind
        self.row = row
        self.points = (ALIEN_ROWS - row) * 10
        pattern = SPRITES[kind][0]
        self.rect = pygame.Rect(FORMATION_X + col * ALIEN_SPACING_X,
                                FORMATION_Y + row * ROW_SPACING,
                                len(pattern[0]) * 3, len(pattern) * 3)

    def draw(self, screen, frame):
        color = ROW_COLORS[self.row]
        pattern = SPRITES[self.kind][frame % 2]
        for y, line in enumerate(pattern):
            for x, ch in enumerate(line):
                if ch == "#":
                    pygame.draw.rect(screen, color, (self.rect.x + x * 3, self.rect.y + y * 3, 3, 3))


class Particle:
    def __init__(self, x, y, color):
        angle = random.uniform(0, 6.2831853)
        speed = random.uniform(40, 180)
        self.x, self.y = x, y
        self.vx, self.vy = math.cos(angle) * speed, math.sin(angle) * speed
        self.life = random.uniform(0.25, 0.6)
        self.color = color

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt

    def draw(self, screen):
        if self.life > 0:
            pygame.draw.rect(screen, self.color, (int(self.x), int(self.y), 3, 3))


class Invaders:
    def __init__(self):
        self.reset()

    def reset(self):
        self.score = 0
        self.lives = START_LIVES
        self.wave = 1
        self.game_over = False
        self.won = False
        self.banner = ""
        self.banner_timer = 0.0
        self.start_wave()

    def start_wave(self):
        self.aliens = [Alien(c, r) for r in range(ALIEN_ROWS) for c in range(ALIEN_COLS)]
        self.total_aliens = len(self.aliens)
        self.direction = 1
        self.frame = 0
        self.move_timer = 0.5
        self.fire_timer = random.uniform(1.0, 1.8)
        self.enemy_bullets = []
        self.player_bullet = None
        self.player = pygame.Rect(WIDTH // 2 - PLAYER_W // 2, PLAYER_Y, PLAYER_W, PLAYER_H)
        self.invulnerable = 1.0
        self.ufo = None
        self.ufo_timer = random.uniform(9.0, 14.0)
        self.particles = []
        self.build_shields()

    def build_shields(self):
        self.shield_cells = []
        for i in range(SHIELD_COUNT):
            origin_x = 62 + i * 140
            for row in range(5):
                for col in range(11):
                    # Round off the corners so the bunkers look like classic shields.
                    if row == 0 and col in (0, 1, 9, 10):
                        continue
                    if row == 1 and col in (0, 10):
                        continue
                    self.shield_cells.append(
                        pygame.Rect(origin_x + col * 5, SHIELD_Y + row * 4, 5, 4))

    def move_player(self, direction, dt):
        if self.game_over or self.won:
            return
        self.player.x = clamp(self.player.x + direction * PLAYER_SPEED * dt,
                              4, WIDTH - PLAYER_W - 4)

    def shoot(self):
        if self.game_over or self.won or self.player_bullet is not None:
            return
        self.player_bullet = pygame.Rect(self.player.centerx - 2, self.player.y - 10, 4, 10)

    def burst(self, x, y, color, count=12):
        for _ in range(count):
            self.particles.append(Particle(x, y, color))

    def hit_player(self):
        if self.invulnerable > 0 or self.game_over or self.won:
            return
        self.burst(self.player.centerx, self.player.centery, PLAYER_COLOR, 24)
        self.lives -= 1
        self.enemy_bullets.clear()
        if self.lives <= 0:
            self.game_over = True
        else:
            self.player.x = WIDTH // 2 - PLAYER_W // 2
            self.invulnerable = 1.6

    def next_wave(self):
        self.score += 200
        if self.wave >= MAX_WAVE:
            self.won = True
            return
        self.wave += 1
        self.start_wave()
        self.banner = "WAVE %d!" % self.wave
        self.banner_timer = 1.4

    def _update_aliens(self, dt):
        self.move_timer -= dt
        if self.move_timer <= 0:
            killed = self.total_aliens - len(self.aliens)
            interval = max(0.11, 0.52 - (self.wave - 1) * 0.06 - killed / self.total_aliens * 0.28)
            self.move_timer = interval
            dx = 9 + self.wave
            dy = 0
            if any((a.rect.left + dx * self.direction < 6
                    or a.rect.right + dx * self.direction > WIDTH - 6) for a in self.aliens):
                self.direction *= -1
                dy = 13
            for alien in self.aliens:
                alien.rect.x += dx * self.direction
                alien.rect.y += dy
            self.frame += 1
            if max((a.rect.bottom for a in self.aliens), default=0) >= PLAYER_Y - 8:
                self.game_over = True

        self.fire_timer -= dt
        if self.fire_timer <= 0:
            self.fire_timer = random.uniform(0.7, 1.9) / (1 + 0.25 * (self.wave - 1))
            if self.aliens and len(self.enemy_bullets) < 3 + self.wave:
                shooter = random.choice(self.aliens)
                bullet = pygame.Rect(shooter.rect.centerx - 2, shooter.rect.bottom, 4, 9)
                self.enemy_bullets.append((bullet, 175 + self.wave * 35))

    def _update_ufo(self, dt):
        if self.ufo is None:
            self.ufo_timer -= dt
            if self.ufo_timer <= 0:
                self.ufo = pygame.Rect(-34, 50, 34, 13)
                self.ufo_dir = random.choice((-1, 1))
                if self.ufo_dir == -1:
                    self.ufo.x = WIDTH
            return
        self.ufo.x += self.ufo_dir * 105 * dt
        if self.ufo.right < 0 or self.ufo.left > WIDTH:
            self.ufo = None
            self.ufo_timer = random.uniform(11.0, 16.0)

    def _erase_cells(self, bullet):
        for cell in self.shield_cells[:]:
            if bullet.colliderect(cell):
                self.shield_cells.remove(cell)
                return True
        return False

    def _update_bullets(self, dt):
        if self.player_bullet is not None:
            b = self.player_bullet
            b.y -= 480 * dt
            if self.ufo is not None and b.colliderect(self.ufo):
                self.score += 150
                self.burst(self.ufo.centerx, self.ufo.centery, UFO_COLOR, 20)
                self.ufo = None
                self.ufo_timer = random.uniform(11.0, 16.0)
                self.player_bullet = None
            if self.player_bullet is not None:
                for alien in self.aliens[:]:
                    if b.colliderect(alien.rect):
                        self.score += alien.points
                        self.burst(alien.rect.centerx, alien.rect.centery,
                                   ROW_COLORS[alien.row], 10)
                        self.aliens.remove(alien)
                        self.player_bullet = None
                        break
            if self.player_bullet is not None:
                if self._erase_cells(b):
                    self.player_bullet = None
                elif b.bottom < TOP_BAR:
                    self.player_bullet = None

        for item in self.enemy_bullets[:]:
            bullet, speed = item
            bullet.y += speed * dt
            if bullet.colliderect(self.player):
                self.enemy_bullets.remove(item)
                self.hit_player()
                continue
            if self._erase_cells(bullet) or bullet.top > PLAY_BOTTOM:
                self.enemy_bullets.remove(item)

    def update(self, dt):
        if self.won or self.game_over:
            for p in self.particles[:]:
                p.update(dt)
                if p.life <= 0:
                    self.particles.remove(p)
            return
        if self.banner_timer > 0:
            self.banner_timer = max(0.0, self.banner_timer - dt)
        self.invulnerable = max(0.0, self.invulnerable - dt)
        for p in self.particles[:]:
            p.update(dt)
            if p.life <= 0:
                self.particles.remove(p)
        self._update_aliens(dt)
        self._update_ufo(dt)
        self._update_bullets(dt)
        if not self.aliens and not self.game_over and not self.won:
            self.next_wave()


def draw_ship(screen, rect, color, blink=False):
    if blink:
        return
    pygame.draw.polygon(screen, color, [
        (rect.centerx, rect.y),
        (rect.right, rect.bottom),
        (rect.left, rect.bottom),
    ])
    pygame.draw.rect(screen, (245, 250, 255), (rect.centerx - 2, rect.y + 10, 4, 6))


def center_text(screen, font, text, color, cx, cy):
    surf = font.render(text, True, color)
    screen.blit(surf, (cx - surf.get_width() // 2, cy - surf.get_height() // 2))


def draw(screen, game, fonts):
    big, mid, small = fonts
    screen.fill(BG)
    for y in range(TOP_BAR + 20, PLAY_BOTTOM, 46):
        for x in range(18, WIDTH, 46):
            pygame.draw.rect(screen, (22, 26, 48), (x, y, 2, 2))

    for cell in game.shield_cells:
        pygame.draw.rect(screen, (75, 230, 160), cell)
    for alien in game.aliens:
        alien.draw(screen, game.frame)
    if game.ufo is not None:
        pygame.draw.rect(screen, UFO_COLOR, game.ufo, border_radius=3)
        pygame.draw.rect(screen, (255, 210, 235),
                         (game.ufo.x + 8, game.ufo.y + 4, game.ufo.w - 16, 4))
    if game.player_bullet is not None:
        pygame.draw.rect(screen, (255, 245, 170), game.player_bullet)
    for bullet, _ in game.enemy_bullets:
        pygame.draw.rect(screen, (255, 130, 150), bullet)
    for p in game.particles:
        p.draw(screen)
    blink = game.invulnerable > 0 and int(game.invulnerable * 12) % 2 == 0
    if not game.game_over:
        draw_ship(screen, game.player, PLAYER_COLOR, blink)

    pygame.draw.rect(screen, BAR, (0, 0, WIDTH, TOP_BAR))
    hud = "SCORE %d    LIVES %d    WAVE %d/%d" % (game.score, max(0, game.lives),
                                                   game.wave, MAX_WAVE)
    center_text(screen, small, hud, TEXT, WIDTH // 2, TOP_BAR // 2)
    pygame.draw.rect(screen, BAR, (0, PLAY_BOTTOM, WIDTH, BOTTOM_BAR))
    center_text(screen, small,
                "Arrows / A-D: move   |   Space: shoot   |   R: restart   |   Esc: exit",
                MUTED, WIDTH // 2, PLAY_BOTTOM + BOTTOM_BAR // 2)

    if game.banner_timer > 0:
        center_text(screen, mid, game.banner, (255, 220, 100), WIDTH // 2, HEIGHT // 2 - 20)

    if game.won or game.game_over:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((5, 6, 16, 200))
        screen.blit(overlay, (0, 0))
        title = "GALAXY SAVED!" if game.won else "GAME OVER"
        color = (90, 240, 170) if game.won else (255, 110, 130)
        center_text(screen, big, title, color, WIDTH // 2, HEIGHT // 2 - 40)
        center_text(screen, mid, "SCORE %d  |  WAVE %d" % (game.score, game.wave),
                    TEXT, WIDTH // 2, HEIGHT // 2 + 8)
        center_text(screen, mid, "Press R to play again", MUTED, WIDTH // 2, HEIGHT // 2 + 52)


def quit_game():
    pygame.quit()
    sys.exit()


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Space Invaders - PixelVault")
    clock = pygame.time.Clock()
    fonts = (pygame.font.Font(None, 44), pygame.font.Font(None, 32), pygame.font.Font(None, 18))
    game = Invaders()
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
                    game.shoot()
        keys = pygame.key.get_pressed()
        direction = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
        if direction:
            game.move_player(direction, dt)
        game.update(dt)
        draw(screen, game, fonts)
        pygame.display.flip()


if __name__ == "__main__":
    main()
