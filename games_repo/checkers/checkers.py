# Checkers (English draughts) - PixelVault edition (Pygame)
# Click a red piece, then click a highlighted square to move or capture.
# Captures are mandatory, kings can jump backwards, multi-jumps are supported.
# R / N: new game | Esc: quit
import random
import sys

import pygame

WIDTH, HEIGHT = 640, 480
FPS = 30
N = 8
CELL = 48
BX, BY = 24, 52
BOARD = N * CELL
PANEL_X = BX + BOARD + 16

BG = (16, 19, 32)
PANEL = (26, 30, 52)
LIGHT = (206, 214, 236)
DARK = (48, 58, 96)
TEXT = (235, 238, 255)
MUTED = (150, 156, 195)
RED = (232, 90, 100)
BLUE = (86, 150, 245)
GOLD = (246, 200, 86)
GOOD = (72, 210, 150)
BAD = (246, 112, 112)

DIRECTIONS = ((-1, -1), (-1, 1), (1, -1), (1, 1))


# ------------------------------------------------------------------ logic
def inside(r, c):
    return 0 <= r < N and 0 <= c < N


def side_of(piece):
    return "r" if piece in ("r", "R") else "b" if piece in ("b", "B") else None


def is_enemy(piece, side):
    return piece in (("b", "B") if side == "r" else ("r", "R"))


def is_own(piece, side):
    return piece in (("r", "R") if side == "r" else ("b", "B"))


def dirs_for(piece):
    """A king moves diagonally in all directions; a man only forward."""
    if piece in ("R", "B"):
        return DIRECTIONS
    return ((-1, -1), (-1, 1)) if piece == "r" else ((1, -1), (1, 1))


def new_board():
    board = [[0] * N for _ in range(N)]
    for r in range(3):
        for c in range(N):
            if (r + c) % 2 == 1:
                board[r][c] = "b"
            if (N - 1 - r + c) % 2 == 1:
                board[N - 1 - r][c] = "r"
    return board


def capture_sequences(board, r, c, seen=frozenset()):
    """All jump chains available to one piece. Step = (jumped_cell, landing_cell)."""
    piece = board[r][c]
    result = []
    for dr, dc in dirs_for(piece):
        mr, mc = r + dr, c + dc
        tr, tc = r + 2 * dr, c + 2 * dc
        if not inside(tr, tc) or (mr, mc) in seen:
            continue
        if not is_enemy(board[mr][mc], side_of(piece)) or board[tr][tc] != 0:
            continue
        nxt = [row[:] for row in board]
        nxt[r][c] = 0
        nxt[mr][mc] = 0
        nxt[tr][tc] = piece
        step = ((mr, mc), (tr, tc))
        tails = capture_sequences(nxt, tr, tc, seen | {(mr, mc)})
        if tails:
            for tail in tails:
                result.append({"steps": [step] + tail["steps"]})
        else:
            result.append({"steps": [step]})
    return result


def simple_moves(board, r, c):
    moves = []
    for dr, dc in dirs_for(board[r][c]):
        nr, nc = r + dr, c + dc
        if inside(nr, nc) and board[nr][nc] == 0:
            moves.append({"steps": [(None, (nr, nc))]})
    return moves


def legal_moves(board, side):
    """Captures are mandatory. Returns [{'from': (r, c), 'steps': [...]}, ...]."""
    captures = []
    for r in range(N):
        for c in range(N):
            if is_own(board[r][c], side):
                for seq in capture_sequences(board, r, c):
                    captures.append(dict(seq, **{"from": (r, c)}))
    if captures:
        return captures
    moves = []
    for r in range(N):
        for c in range(N):
            if is_own(board[r][c], side):
                for seq in simple_moves(board, r, c):
                    moves.append(dict(seq, **{"from": (r, c)}))
    return moves


def apply_step(board, pos, step):
    """Apply one move step in place and return the piece's new position."""
    r, c = pos
    piece = board[r][c]
    mid, target = step
    board[r][c] = 0
    if mid is not None:
        board[mid[0]][mid[1]] = 0
    board[target[0]][target[1]] = piece
    return target


def apply_sequence(board, seq):
    new = [row[:] for row in board]
    pos = seq["from"]
    for step in seq["steps"]:
        pos = apply_step(new, pos, step)
    piece = new[pos[0]][pos[1]]
    if piece == "r" and pos[0] == 0:
        new[pos[0]][pos[1]] = "R"
    elif piece == "b" and pos[0] == N - 1:
        new[pos[0]][pos[1]] = "B"
    return new


def evaluate(board):
    """Positive score favours the human (red) player."""
    score = 0
    for r in range(N):
        for c in range(N):
            piece = board[r][c]
            if piece == "r":
                score += 100 + (N - 1 - r) * 6
            elif piece == "R":
                score += 175
            elif piece == "b":
                score -= 100 + r * 6
            elif piece == "B":
                score -= 175
    return score


def minimax(board, side, depth, alpha, beta):
    if depth == 0:
        return evaluate(board)
    moves = legal_moves(board, side)
    if not moves:
        return -10000 if side == "r" else 10000
    if side == "r":
        best = -10 ** 9
        for seq in moves:
            best = max(best, minimax(apply_sequence(board, seq), "b", depth - 1, alpha, beta))
            alpha = max(alpha, best)
            if alpha >= beta:
                break
    else:
        best = 10 ** 9
        for seq in moves:
            best = min(best, minimax(apply_sequence(board, seq), "r", depth - 1, alpha, beta))
            beta = min(beta, best)
            if alpha >= beta:
                break
    return best


def ai_move(board):
    moves = legal_moves(board, "b")
    if not moves:
        return None
    scored = [(minimax(apply_sequence(board, seq), "r", 2, -10 ** 9, 10 ** 9), seq) for seq in moves]
    best = min(score for score, _ in scored)
    return random.choice([seq for score, seq in scored if score <= best + 4])


# ------------------------------------------------------------------ game
class Checkers:
    def __init__(self):
        self.reset()

    def reset(self):
        self.board = new_board()
        self.turn = "r"
        self.selected = None
        self.options = []
        self.pending = None
        self.step_index = 0
        self.last_move = None
        self.winner = None
        self.quiet = 0
        self.ai_due = None
        self.status = "Вы играете красными и ходите первыми"

    def cell_at(self, pos):
        x, y = pos
        if BX <= x < BX + BOARD and BY <= y < BY + BOARD:
            return (y - BY) // CELL, (x - BX) // CELL
        return None

    def finish(self, seq, capture, man_moved):
        """Promote, pass the turn and check for a winner or a draw."""
        r, c = seq
        piece = self.board[r][c]
        if piece == "r" and r == 0:
            self.board[r][c] = "R"
        elif piece == "b" and r == N - 1:
            self.board[r][c] = "B"
        self.quiet = 0 if capture or man_moved else self.quiet + 1
        self.turn = "b" if self.turn == "r" else "r"
        self.selected = None
        self.pending = None
        self.options = []
        if not legal_moves(self.board, self.turn):
            self.winner = "r" if self.turn == "b" else "b"
        elif self.quiet >= 80:
            self.winner = "draw"
        elif self.turn == "b":
            self.status = "Компьютер думает..."
            self.ai_due = pygame.time.get_ticks() + 350
        else:
            self.status = "Ваш ход"

    def click(self, pos):
        if self.winner or self.turn != "r" or self.ai_due is not None:
            return
        cell = self.cell_at(pos)
        if cell is None:
            return
        moves = legal_moves(self.board, "r")
        capture_turn = bool(moves) and moves[0]["steps"][0][0] is not None

        if self.pending is not None:
            step = self.pending[0]["steps"][self.step_index]
            if step[1] != cell:
                self.status = "Нужно продолжить взятие!"
                return
            self.apply_next_step(step)
            return

        if self.selected is None:
            if cell in {m["from"] for m in moves}:
                self.selected = cell
                self.options = [m for m in moves if m["from"] == cell]
                self.status = "Выберите клетку для хода"
            elif capture_turn:
                self.status = "Взятие обязательно!"
            else:
                self.status = "Выберите свою шашку"
            return

        if cell == self.selected:
            self.selected = None
            self.options = []
            self.status = "Выбор снят"
            return

        chosen = [m for m in self.options if m["steps"][0][1] == cell]
        if chosen:
            seq = chosen[0]
            self.last_move = (seq["from"], seq["steps"][0][1])
            self.apply_next_step(seq["steps"][0])
            self.pending = chosen
            self.step_index = 1
            if self.step_index == len(seq["steps"]):
                self.finish(seq["steps"][-1][1], capture_turn, self.board[cell[0]][cell[1]] in ("r", "b"))
            else:
                self.status = "Продолжайте взятие!"
        elif not capture_turn and cell in {m["from"] for m in moves}:
            self.selected = cell
            self.options = [m for m in moves if m["from"] == cell]
            self.status = "Выберите клетку для хода"
        else:
            self.status = "Недопустимый ход"

    def apply_next_step(self, step):
        self.selected = apply_step(self.board, self.selected, step)
        self.last_move = (self.last_move[0] if self.last_move else self.selected, self.selected)
        if self.pending is not None:
            self.step_index += 1
            if self.step_index == len(self.pending[0]["steps"]):
                seq = self.pending[0]["steps"][-1]
                capture = seq[0] is not None
                man = self.board[self.selected[0]][self.selected[1]] in ("r", "b")
                self.finish(self.selected, capture, man)

    def update_ai(self, now):
        if self.winner or self.ai_due is None or now < self.ai_due:
            return
        self.ai_due = None
        seq = ai_move(self.board)
        if seq is None:
            self.winner = "r"
            return
        self.board = apply_sequence(self.board, seq)
        self.last_move = (seq["from"], seq["steps"][-1][1])
        capture = seq["steps"][0][0] is not None
        man = board_piece_before(seq) in ("r", "b")
        self.finish(seq["steps"][-1][1], capture, man)


def board_piece_before(seq):
    """Piece type at the start of a move sequence (for quiet-move counting)."""
    return "b" if len(seq["steps"]) == 1 else "B"


# ---------------------------------------------------------------- drawing
def center_text(screen, font, text, color, cx, cy):
    surf = font.render(text, True, color)
    screen.blit(surf, (cx - surf.get_width() // 2, cy - surf.get_height() // 2))


def wrap_text(screen, font, text, width):
    lines, current = [], ""
    for word in text.split():
        trial = (current + " " + word).strip()
        if font.size(trial)[0] <= width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def draw_piece(screen, font, r, c, piece):
    x = BX + c * CELL + CELL // 2
    y = BY + r * CELL + CELL // 2
    base = RED if piece in ("r", "R") else BLUE
    dark = (110, 40, 48) if piece in ("r", "R") else (34, 72, 140)
    pygame.draw.circle(screen, (12, 14, 26), (x + 2, y + 3), 19)
    pygame.draw.circle(screen, dark, (x, y), 19)
    pygame.draw.circle(screen, base, (x, y), 16)
    pygame.draw.circle(screen, tuple(min(255, v + 55) for v in base), (x - 4, y - 5), 5)
    if piece in ("R", "B"):
        pygame.draw.circle(screen, GOLD, (x, y), 12, 2)
        center_text(screen, font, "K", GOLD, x, y + 1)


def draw(screen, game, fonts, mouse):
    big, mid, small = fonts
    screen.fill(BG)
    center_text(screen, mid, "CHECKERS", TEXT, BX + BOARD // 2, 26)

    for r in range(N):
        for c in range(N):
            x, y = BX + c * CELL, BY + r * CELL
            pygame.draw.rect(screen, LIGHT if (r + c) % 2 == 0 else DARK, (x, y, CELL, CELL))
    if game.last_move:
        for pos in game.last_move:
            x, y = BX + pos[1] * CELL, BY + pos[0] * CELL
            pygame.draw.rect(screen, GOLD, (x, y, CELL, CELL), 3)
    if game.selected is not None:
        x, y = BX + game.selected[1] * CELL, BY + game.selected[0] * CELL
        pygame.draw.rect(screen, GOOD, (x + 2, y + 2, CELL - 4, CELL - 4), 4)
        targets = [m["steps"][game.step_index][1] for m in game.pending] if game.pending else \
                  [m["steps"][0][1] for m in game.options]
        for tr, tc in set(targets):
            tx, ty = BX + tc * CELL + CELL // 2, BY + tr * CELL + CELL // 2
            pygame.draw.circle(screen, (40, 200, 150, 120), (tx, ty), 15, 4)
    mx, my = mouse
    if not game.winner and game.cell_at(mouse) is not None and game.turn == "r" and game.ai_due is None:
        cell = game.cell_at(mouse)
        if is_own(game.board[cell[0]][cell[1]], "r"):
            pygame.draw.rect(screen, (255, 255, 255), (BX + cell[1] * CELL, BY + cell[0] * CELL, CELL, CELL), 2)

    for r in range(N):
        for c in range(N):
            if game.board[r][c]:
                draw_piece(screen, small, r, c, game.board[r][c])

    pygame.draw.rect(screen, PANEL, (PANEL_X, BY, 192, BOARD), border_radius=10)
    center_text(screen, mid, "ХОД", MUTED, PANEL_X + 96, 74)
    dot_color = RED if game.turn == "r" else BLUE
    pygame.draw.circle(screen, dot_color, (PANEL_X + 30, 104), 8)
    who = "Вы (красные)" if game.turn == "r" else "PC (синие)"
    center_text(screen, small, who, TEXT, PANEL_X + 104, 104)

    red_count = sum(1 for row in game.board for p in row if p in ("r", "R"))
    blue_count = sum(1 for row in game.board for p in row if p in ("b", "B"))
    for i, (label, value, color) in enumerate((("Вы", red_count, RED), ("PC", blue_count, BLUE))):
        y = 140 + i * 42
        pygame.draw.rect(screen, (38, 44, 74), (PANEL_X + 16, y, 160, 32), border_radius=6)
        center_text(screen, small, label, color, PANEL_X + 60, y + 16)
        center_text(screen, small, str(value), TEXT, PANEL_X + 135, y + 16)

    pygame.draw.line(screen, (70, 78, 126), (PANEL_X + 16, 234), (PANEL_X + 176, 234), 2)
    for i, line in enumerate(wrap_text(screen, small, game.status, 166)[:5]):
        center_text(screen, small, line, MUTED, PANEL_X + 96, 258 + i * 22)
    center_text(screen, small, "Взятия обязательны", MUTED, PANEL_X + 96, 396)
    center_text(screen, small, "K = king (damka)", GOLD, PANEL_X + 96, 420)

    center_text(screen, small, "Click: select / move    R,N: new game    Esc: quit", TEXT, WIDTH // 2, 458)

    if game.winner:
        overlay = pygame.Surface((WIDTH, HEIGHT))
        overlay.set_alpha(190)
        overlay.fill((8, 10, 22))
        screen.blit(overlay, (0, 0))
        pygame.draw.rect(screen, PANEL, (110, 155, 420, 170), border_radius=14)
        pygame.draw.rect(screen, GOOD if game.winner == "r" else BAD, (110, 155, 420, 170), 3, border_radius=14)
        title = {"r": "Вы победили!", "b": "Победа компьютера", "draw": "Ничья"}[game.winner]
        center_text(screen, big, title, GOOD if game.winner == "r" else TEXT, WIDTH // 2, 215)
        center_text(screen, mid, "Press R to play again", TEXT, WIDTH // 2, 275)


def quit_game():
    pygame.quit()
    sys.exit()


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Checkers - PixelVault")
    clock = pygame.time.Clock()
    fonts = (pygame.font.Font(None, 48), pygame.font.Font(None, 28), pygame.font.Font(None, 22))
    game = Checkers()
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                quit_game()
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    quit_game()
                elif e.key in (pygame.K_r, pygame.K_n):
                    game.reset()
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                game.click(e.pos)
        game.update_ai(pygame.time.get_ticks())
        draw(screen, game, fonts, pygame.mouse.get_pos())
        pygame.display.flip()
        clock.tick(FPS)


if __name__ == "__main__":
    main()
