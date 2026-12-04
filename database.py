"""PixelVault: SQLite-слой, каталог игр и миграции схемы.

Модуль намеренно не зависит от Flask: его можно использовать и из консоли.
"""
import os
import sqlite3

from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def cover(name: str) -> str:
    """Локальная SVG-обложка из static/covers/ — работает без интернета."""
    return f"/static/covers/{name}.svg"


# Дополнительная информация для страницы игры: управление, год, рейтинг по умолчанию.
GAME_META = {
    "memorypuzzle": ("Клик мышью: открыть карточку", 2024, 4.6),
    "slidepuzzle": ("Стрелки или клик по фишке", 2024, 4.5),
    "simulate": ("Клик по кнопкам: повторить последовательность", 2024, 4.7),
    "tetramino": ("← →: движение · ↑: поворот · ↓: ускорение", 2024, 4.9),
    "starpusher": ("Стрелки/WASD: толкать ящики · R: уровень заново", 2024, 4.8),
    "wormy": ("Стрелки/WASD: направление змейки", 2024, 4.4),
    "fourinarow": ("Клик/цифры 1-7: бросить фишку", 2024, 4.6),
    "inkspill": ("Клик мышью: залить область", 2024, 4.5),
    "squirrel": ("Стрелки/WASD: движение и поедание", 2024, 4.3),
    "flippy": ("Клик мышью: поставить фишку", 2024, 4.7),
    "sudoku": ("Клик + цифры 1-9 · H: подсказка", 2025, 4.8),
    "game2048": ("Стрелки/WASD: сдвинуть плитки", 2025, 4.8),
    "minesweeper": ("ЛКМ: открыть · ПКМ: флажок", 2025, 4.7),
    "tictactoe": ("Клик мышью: поставить крестик", 2025, 4.4),
    "pong": ("Мышь или W/S · Space: подача", 2025, 4.6),
    "breakout": ("Мышь/← →/A D: ракетка · Space/клик: запустить мяч", 2026, 4.8),
    "spaceinvaders": ("← →/A D: движение · Space: выстрел", 2026, 4.8),
    "asteroids": ("A D/← →: поворот · W/↑: тяга · Space: выстрел · Shift: прыжок", 2026, 4.7),
    "lunarlander": ("← →/A D: поворот · ↑/W: тяга", 2026, 4.7),
    "pacman": ("Стрелки/WASD: движение · Enter/Space: следующий уровень", 2026, 4.9),
    "flappy": ("Space/↑/W/клик: взмах крыльев", 2026, 4.6),
    "whackamole": ("Клик мышью по кротам · Space: старт", 2026, 4.5),
    "checkers": ("ЛКМ: выбрать шашку и клетку", 2026, 4.7),
    "battleship": ("ЛКМ: расстановка и выстрел · P: случайно · Space: поворот", 2026, 4.6),
    "mastermind": ("ЛКМ/1–6: цвет · Enter: подтвердить · Backspace: отмена", 2026, 4.5),
}


# (title, genre, edition, base_price, discount_percent, script_name, cover_url, description)
# script_name — путь внутри games_repo/: "папка/файл.py"
CATALOG = [
    ("Memory Puzzle", "Brain / Puzzle", "Indie", 4.99, 0, "memorypuzzle/memorypuzzle.py", cover("memorypuzzle"),
     "Тренировка памяти: открывайте карточки и находите парные фигуры."),
    ("Slide Puzzle", "Puzzle / Classic", "Standard", 5.99, 10, "slidepuzzle/slidepuzzle.py", cover("slidepuzzle"),
     "Классические пятнашки: соберите цифры по порядку, двигая фишки."),
    ("Simulate (Simon)", "Arcade / Sound", "Indie", 4.99, 0, "simulate/simulate.py", cover("simulate"),
     "Музыкальная аркада: повторяйте световые и звуковые последовательности."),
    ("Tetromino", "Arcade / Retro", "Deluxe", 9.99, 15, "tetramino/tetramino.py", cover("tetromino"),
     "Легендарный тетрис: падающие фигуры, уровни и музыка."),
    ("Star Pusher", "Strategy / Puzzle", "Deluxe", 12.99, 20, "starpusher/starpusher.py", cover("starpusher"),
     "Пространственная головоломка в духе Сокобана: двигайте ящики на звёзды."),
    ("Wormy (Змейка)", "Classic / Arcade", "Indie", 3.99, 0, "wormy/wormy.py", cover("wormy"),
     "Классическая змейка: собирайте яблоки, растите и не врезайтесь в стены."),
    ("Four in a Row", "Board Game", "Standard", 6.99, 0, "fourinarow/fourinarow.py", cover("fourinarow"),
     "Соберите линию из четырёх фишек раньше соперника."),
    ("Ink Spill", "Strategy / Puzzle", "Indie", 5.99, 10, "inkspill/inkspill.py", cover("inkspill"),
     "Залейте всё поле одним цветом за ограниченное число ходов."),
    ("Squirrel", "Action / Survival", "Indie", 6.99, 0, "squirrel/squirrel.py", cover("squirrel"),
     "Выживание: съедайте тех, кто меньше вас, и растите."),
    ("Flippy (Reversi)", "Board Game / Strategy", "Standard", 5.49, 0, "flippy/flippy.py", cover("flippy"),
     "Реверси против компьютера: захватывайте фишки соперника."),
    # ---- игры, добавленные в PixelVault ----
    ("Sudoku", "Puzzle / Logic", "Deluxe", 3.99, 25, "sudoku/sudoku.py", cover("sudoku"),
     "Судоку с единственным решением, подсказками, таймером и подсветкой ошибок."),
    ("2048", "Puzzle / Casual", "Indie", 2.99, 0, "game2048/game2048.py", cover("game2048"),
     "Сливайте одинаковые плитки и доберитесь до 2048."),
    ("Minesweeper (Сапёр)", "Puzzle / Classic", "Standard", 2.99, 0, "minesweeper/minesweeper.py", cover("minesweeper"),
     "Классический «Сапёр»: флажки, быстрое открытие и безопасный первый ход."),
    ("Tic-Tac-Toe", "Board Game / Casual", "Standard", 1.99, 0, "tictactoe/tictactoe.py", cover("tictactoe"),
     "Крестики-нолики против компьютера с тремя уровнями сложности."),
    ("Pong", "Arcade / Classic", "Indie", 2.49, 10, "pong/pong.py", cover("pong"),
     "Теннис из 1972 года: играйте мышью или клавишами до 7 очков."),
    # ---- новейшее обновление: аркады ----
    ("Breakout", "Arcade / Classic", "Standard", 3.49, 15, "breakout/breakout.py", cover("breakout"),
     "Разбивайте кирпичи ракеткой: несколько уровней, жизни и комбо-очки."),
    ("Space Invaders", "Arcade / Retro", "Deluxe", 6.99, 20, "spaceinvaders/spaceinvaders.py", cover("spaceinvaders"),
     "Знаменитые пришельцы: отражайте атаки, прячьтесь за укрытия и набирайте очки."),
    ("Asteroids", "Arcade / Retro", "Indie", 4.49, 0, "asteroids/asteroids.py", cover("asteroids"),
     "Вращайте корабль, стреляйте по астероидам и не дайте им вас раздавить."),
    ("Lunar Lander", "Arcade / Simulation", "Standard", 3.99, 0, "lunarlander/lunarlander.py", cover("lunarlander"),
     "Посадка на Луну: управляйте тягой, экономьте топливо и садитесь ровно."),
    # ---- новейшее обновление: экшен ----
    ("Pac-Man Maze", "Arcade / Action", "Deluxe", 7.99, 10, "pacman/pacman.py", cover("pacman"),
     "Собирайте точки в лабиринте, убегайте от призраков и ешьте их после супер-точки."),
    ("Flappy Pixel", "Arcade / Casual", "Indie", 2.99, 0, "flappy/flappy.py", cover("flappy"),
     "Летите между трубами, отмахиваясь крыльями, и ставьте личный рекорд."),
    ("Whack-a-Mole", "Arcade / Reflex", "Standard", 2.49, 10, "whackamole/whackamole.py", cover("whackamole"),
     "Бейте по кротам, пока они выглядывают: комбо, скорости и счёт на время."),
    # ---- новейшее обновление: настольные ----
    ("Checkers", "Board Game / Strategy", "Standard", 5.99, 0, "checkers/checkers.py", cover("checkers"),
     "Шашки против компьютера: взятия, цепочки прыжков и превращение в дамку."),
    ("Battleship", "Board Game / Tactics", "Deluxe", 6.49, 15, "battleship/battleship.py", cover("battleship"),
     "Морской бой: расставьте флот и потопите корабли противника."),
    ("Mastermind", "Board Game / Logic", "Indie", 3.99, 0, "mastermind/mastermind.py", cover("mastermind"),
     "Угадайте секретный код за 10 попыток по подсказкам точных и частичных совпадений."),
]


class DatabaseManager:
    _instance = None
    DB_NAME = os.path.join(BASE_DIR, "pixelvault.db")

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def connect(self):
        conn = sqlite3.connect(self.DB_NAME, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    @staticmethod
    def _add_column(conn, table: str, name: str, definition: str):
        columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
        if name not in columns:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")

    def init_db(self):
        conn = self.connect()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                wallet_balance REAL DEFAULT 50.0,
                is_admin INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS games (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                genre TEXT NOT NULL,
                edition TEXT NOT NULL,
                base_price REAL NOT NULL,
                discount_percent INTEGER DEFAULT 0,
                script_name TEXT NOT NULL,
                cover_url TEXT NOT NULL,
                description TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS library (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                game_id INTEGER NOT NULL,
                paid_price REAL NOT NULL,
                payment_method TEXT NOT NULL,
                purchased_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(game_id) REFERENCES games(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS activity_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS favorites (
                username TEXT NOT NULL,
                game_id INTEGER NOT NULL,
                PRIMARY KEY (username, game_id),
                FOREIGN KEY(game_id) REFERENCES games(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS game_stats (
                username TEXT NOT NULL,
                game_id INTEGER NOT NULL,
                launches INTEGER DEFAULT 0,
                last_played TIMESTAMP,
                PRIMARY KEY (username, game_id),
                FOREIGN KEY(game_id) REFERENCES games(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                game_id INTEGER NOT NULL,
                rating INTEGER NOT NULL,
                comment TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(game_id) REFERENCES games(id) ON DELETE CASCADE
            );
        """)

        # Мягкие миграции для баз, созданных в более старых версиях проекта.
        self._add_column(conn, "games", "controls", "TEXT DEFAULT ''")
        self._add_column(conn, "games", "release_year", "INTEGER DEFAULT 2025")
        self._add_column(conn, "games", "rating", "REAL DEFAULT 4.5")

        # Исправление: обложка Tetromino называлась tetramino.svg, а файл — tetromino.svg.
        conn.execute("UPDATE games SET cover_url = '/static/covers/tetromino.svg' "
                     "WHERE cover_url = '/static/covers/tetramino.svg'")

        # Пароли больше не храним в открытом виде.
        for row in conn.execute("SELECT id, password FROM users").fetchall():
            password = row["password"] or ""
            if not (password.startswith("pbkdf2:") or password.startswith("scrypt:")):
                conn.execute("UPDATE users SET password = ? WHERE id = ?",
                             (generate_password_hash(password), row["id"]))

        # Защита от повторной покупки одной и той же игры.
        duplicates = conn.execute("""
            SELECT username, game_id, COUNT(*) AS n FROM library
            GROUP BY username, game_id HAVING n > 1
        """).fetchall()
        for dup in duplicates:
            ids = [r["id"] for r in conn.execute(
                "SELECT id FROM library WHERE username = ? AND game_id = ? ORDER BY id",
                (dup["username"], dup["game_id"]))][1:]
            conn.executemany("DELETE FROM library WHERE id = ?", [(i,) for i in ids])
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_library_user_game ON library(username, game_id)")
        review_dupes = conn.execute("""
            SELECT username, game_id, COUNT(*) AS n FROM reviews
            GROUP BY username, game_id HAVING n > 1
        """).fetchall()
        for dup in review_dupes:
            ids = [r["id"] for r in conn.execute(
                "SELECT id FROM reviews WHERE username = ? AND game_id = ? ORDER BY id",
                (dup["username"], dup["game_id"]))][1:]
            conn.executemany("DELETE FROM reviews WHERE id = ?", [(i,) for i in ids])
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_reviews_user_game ON reviews(username, game_id)")

        # Администратор и тестовый игрок по умолчанию.
        conn.execute("""
            INSERT OR IGNORE INTO users (username, password, wallet_balance, is_admin)
            VALUES (?, ?, ?, ?)
        """, ("admin", generate_password_hash("admin"), 500.0, 1))
        conn.execute("""
            INSERT OR IGNORE INTO users (username, password, wallet_balance, is_admin)
            VALUES (?, ?, ?, ?)
        """, ("PlayerOne", generate_password_hash("123"), 50.0, 0))

        # Каталог синхронизируется по script_name: новые игры появляются и в старой БД.
        existing = {r["script_name"] for r in conn.execute("SELECT script_name FROM games")}
        for title, genre, edition, price, discount, script, image, description in CATALOG:
            if script in existing:
                continue
            controls, year, rating = GAME_META.get(script.split("/")[0], ("Смотрите подсказку в игре", 2026, 4.5))
            conn.execute("""
                INSERT INTO games (title, genre, edition, base_price, discount_percent,
                                   script_name, cover_url, description, controls, release_year, rating)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (title, genre, edition, price, discount, script, image, description, controls, year, rating))

        conn.commit()
        conn.close()
