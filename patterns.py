from abc import ABC, abstractmethod
import os
import sys
import subprocess
import time
from database import DatabaseManager

TAX_PERCENT = 5.0  # единый источник правды для магазина и покупки


# ==========================================
# 1. FACTORY METHOD PATTERN (Типы изданий игр)
# ==========================================
class GameProduct(ABC):
    def __init__(self, row):
        self.id = row["id"]
        self.title = row["title"]
        self.genre = row["genre"]
        self.edition = row["edition"]
        self.base_price = row["base_price"]
        self.discount_percent = row["discount_percent"]
        self.script_name = row["script_name"]
        self.cover_url = row["cover_url"]
        self.description = row["description"]

    @abstractmethod
    def get_bonus_badge(self) -> str:
        pass


class StandardGame(GameProduct):
    def get_bonus_badge(self) -> str:
        return "Базовая версия"


class DeluxeGame(GameProduct):
    def get_bonus_badge(self) -> str:
        return "Deluxe + Артбук"


class IndieGame(GameProduct):
    def get_bonus_badge(self) -> str:
        return "Indie Выбор курса"


class GameFactory:
    @staticmethod
    def create_game(row) -> GameProduct:
        edition = row["edition"]
        if edition == "Deluxe":
            return DeluxeGame(row)
        elif edition == "Indie":
            return IndieGame(row)
        return StandardGame(row)


# ==========================================
# 2. DECORATOR PATTERN (Расчет цен, скидок и налогов)
# ==========================================
class PriceComponent(ABC):
    @abstractmethod
    def get_price(self) -> float:
        pass


class BasePrice(PriceComponent):
    def __init__(self, amount: float):
        self._amount = amount

    def get_price(self) -> float:
        return self._amount


class PriceDecorator(PriceComponent):
    def __init__(self, wrapped: PriceComponent):
        self._wrapped = wrapped

    def get_price(self) -> float:
        return self._wrapped.get_price()


class DiscountDecorator(PriceDecorator):
    def __init__(self, wrapped: PriceComponent, discount_percent: int):
        super().__init__(wrapped)
        self._discount = discount_percent

    def get_price(self) -> float:
        price = self._wrapped.get_price()
        return round(price * (1 - self._discount / 100), 2)


class TaxDecorator(PriceDecorator):
    def __init__(self, wrapped: PriceComponent, tax_percent: float = 5.0):
        super().__init__(wrapped)
        self._tax = tax_percent

    def get_price(self) -> float:
        price = self._wrapped.get_price()
        return round(price * (1 + self._tax / 100), 2)


# ==========================================
# 3. STRATEGY PATTERN (Способы оплаты)
# ==========================================
class PaymentStrategy(ABC):
    @abstractmethod
    def pay(self, amount: float) -> str:
        pass


class SteamWalletPayment(PaymentStrategy):
    def pay(self, amount: float) -> str:
        return f"Кошелёк PixelVault · ${amount:.2f}"


class CreditCardPayment(PaymentStrategy):
    def pay(self, amount: float) -> str:
        return f"Карта (демо-оплата) · ${amount:.2f}"


class CryptoPayment(PaymentStrategy):
    def pay(self, amount: float) -> str:
        return f"USDT (демо-оплата) · ${amount:.2f}"


# ==========================================
# 4. OBSERVER PATTERN (Лента активности)
# ==========================================
class Observer(ABC):
    @abstractmethod
    def update(self, event_message: str):
        pass


class DatabaseLogObserver(Observer):
    def update(self, event_message: str):
        db = DatabaseManager()
        conn = db.connect()
        conn.execute("INSERT INTO activity_logs (message) VALUES (?)", (event_message,))
        conn.commit()
        conn.close()


class EventManager:
    def __init__(self):
        self._observers: list[Observer] = []

    def subscribe(self, observer: Observer):
        self._observers.append(observer)

    def notify(self, message: str):
        for obs in self._observers:
            obs.update(message)


# ==========================================
# 5. COMMAND PATTERN (Запуск Pygame игр из подпапок)
# ==========================================
class LaunchGameCommand:
    def __init__(self, script_path: str, game_title: str, username: str):
        self.script_path = script_path
        self.game_title = game_title
        self.username = username

    def execute(self):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        games_root = os.path.realpath(os.path.join(base_dir, "games_repo"))
        full_script_path = os.path.realpath(os.path.join(games_root, self.script_path))

        # Не разрешаем выход за пределы games_repo/ (защита от «../» в админке)
        if os.path.commonpath([games_root, full_script_path]) != games_root:
            raise FileNotFoundError("Недопустимый путь к файлу игры.")

        # Рабочая папка игры — там лежат её текстуры, уровни и звуки
        game_dir = os.path.dirname(full_script_path)

        if not os.path.isfile(full_script_path) or not full_script_path.endswith(".py"):
            raise FileNotFoundError(f"Файл игры '{self.script_path}' не найден в папке games_repo/.")

        # Запуск Pygame процесса с правильной рабочей директорией (cwd).
        # stderr пишем в logs/<игра>.log — иначе причину падения не увидеть.
        logs_dir = os.path.join(base_dir, "logs")
        os.makedirs(logs_dir, exist_ok=True)
        log_path = os.path.join(logs_dir, os.path.splitext(os.path.basename(full_script_path))[0] + ".log")
        with open(log_path, "w", encoding="utf-8") as log:
            proc = subprocess.Popen([sys.executable, full_script_path], cwd=game_dir,
                                    stdout=subprocess.DEVNULL, stderr=log)
        time.sleep(0.7)
        code = proc.poll()
        if code not in (None, 0):
            hint = ""
            try:
                with open(log_path, "r", encoding="utf-8", errors="replace") as fp:
                    tail = [line.strip() for line in fp.read().splitlines() if line.strip()]
                if tail:
                    hint = f" Причина: {tail[-1][:160]}"
            except OSError:
                pass
            raise OSError(f"Игра сразу закрылась (код {code}).{hint} Полный лог: logs/{os.path.basename(log_path)}")

        # Уведомляем Observer о запуске
        events = EventManager()
        events.subscribe(DatabaseLogObserver())
        events.notify(f"Игрок '{self.username}' запустил игру «{self.game_title}»")


# ==========================================
# 6. FACADE PATTERN (Управление покупками и кошельком)
# ==========================================
class PurchaseFacade:
    def __init__(self):
        self.db = DatabaseManager()
        self.events = EventManager()
        self.events.subscribe(DatabaseLogObserver())

    def buy_game(self, username: str, game_id: int, payment_type: str, apply_tax: bool = True) -> float:
        conn = self.db.connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            # 1. Проверяем существование игры
            game_row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
            if not game_row:
                raise ValueError("Игра не найдена.")

            # 2. Проверяем, куплена ли игра ранее
            existing = conn.execute(
                "SELECT id FROM library WHERE username = ? AND game_id = ?",
                (username, game_id)
            ).fetchone()
            if existing:
                raise ValueError("Эта игра уже есть в вашей библиотеке!")

            # 3. Рассчитываем итоговую стоимость через декораторы
            price_comp: PriceComponent = BasePrice(game_row["base_price"])
            if game_row["discount_percent"] > 0:
                price_comp = DiscountDecorator(price_comp, game_row["discount_percent"])
            if apply_tax:
                price_comp = TaxDecorator(price_comp, TAX_PERCENT)
            final_price = price_comp.get_price()

            # 4. Все способы оплаты в учебном проекте виртуальные — списываем бонусы.
            user_row = conn.execute("SELECT wallet_balance FROM users WHERE username = ?", (username,)).fetchone()
            if not user_row:
                raise ValueError("Пользователь не найден.")
            current_balance = user_row["wallet_balance"]

            if current_balance < final_price:
                raise ValueError(
                    f"Недостаточно бонусов! Нужно: ${final_price:.2f}, а у вас: ${current_balance:.2f}. "
                    "Попросите админа начислить баллы.")

            # Условие в WHERE делает списание атомарным: два параллельных запроса
            # не смогут увести баланс в минус.
            charged = conn.execute(
                "UPDATE users SET wallet_balance = ROUND(wallet_balance - ?, 2) "
                "WHERE username = ? AND wallet_balance >= ?",
                (final_price, username, final_price)).rowcount
            if not charged:
                raise ValueError("Недостаточно бонусов для покупки.")

            # 5. Применяем стратегию оплаты (в чеке остаётся выбранный способ)
            strategies = {
                "wallet": SteamWalletPayment(),
                "card": CreditCardPayment(),
                "crypto": CryptoPayment()
            }
            strategy = strategies.get(payment_type, SteamWalletPayment())
            payment_info = strategy.pay(final_price)

            # 6. Добавляем игру в библиотеку пользователя
            conn.execute("""
                INSERT INTO library (username, game_id, paid_price, payment_method)
                VALUES (?, ?, ?, ?)
            """, (username, game_id, final_price, payment_info))
            conn.commit()

            # 7. Логируем событие через паттерн Observer
            self.events.notify(f"Игрок '{username}' купил «{game_row['title']}» за ${final_price:.2f}")
            return final_price
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

# ==========================================
# 7. CHAIN OF RESPONSIBILITY (Достижения игрока)
# ==========================================
class Achievement:
    """Одно достижение с прогрессом (используется страницей /achievements)."""

    def __init__(self, key, icon, title, description, current, target):
        self.key = key
        self.icon = icon
        self.title = title
        self.description = description
        self.current = min(current, target)
        self.target = target
        self.unlocked = current >= target

    @property
    def percent(self) -> int:
        return int(100 * self.current / self.target) if self.target else 100

    def as_dict(self):
        return {
            "key": self.key, "icon": self.icon, "title": self.title,
            "description": self.description, "current": self.current,
            "target": self.target, "percent": self.percent, "unlocked": self.unlocked,
        }


class AchievementHandler:
    """Звено цепочки: если условие выполнено — добавляет достижение и передаёт дальше."""

    def __init__(self, key, icon, title, description, target, field):
        self.key, self.icon, self.title = key, icon, title
        self.description, self.target, self.field = description, target, field
        self._next = None

    def set_next(self, handler):
        self._next = handler
        return handler

    def check(self, context):
        return context.get(self.field, 0) >= self.target

    def handle(self, context, results):
        if self.check(context):
            results.append(Achievement(self.key, self.icon, self.title, self.description,
                                       context.get(self.field, 0), self.target).as_dict())
        if self._next:
            self._next.handle(context, results)
        return results


def build_achievement_chain():
    """Собирает цепочку проверок: от простых достижений к редким."""
    specs = [
        ("first_game", "🎮", "Первая игра", "Купите первую игру в магазине", 1, "owned"),
        ("collector5", "📚", "Начинающий коллекционер", "Соберите 5 игр в библиотеке", 5, "owned"),
        ("collector10", "🏆", "Настоящий коллекционер", "Соберите 10 игр в библиотеке", 10, "owned"),
        ("collector20", "👑", "Хранитель Vault'а", "Соберите 20 игр в библиотеке", 20, "owned"),
        ("first_launch", "▶️", "Первый запуск", "Запустите любую игру", 1, "launches"),
        ("player10", "🕹️", "Игрок дня", "Запустите игры 10 раз", 10, "launches"),
        ("critic", "✍️", "Критик", "Оставьте первый отзыв", 1, "reviews"),
        ("curator", "💜", "Куратор", "Добавьте 3 игры в избранное", 3, "favorites"),
        ("spender", "💸", "Щедрый игрок", "Потратьте $50 на игры", 50, "spent"),
        ("rich", "💎", "Богач", "Имейте $100 на кошельке", 100, "balance"),
    ]
    handlers = [AchievementHandler(*spec) for spec in specs]
    for first, second in zip(handlers, handlers[1:]):
        first.set_next(second)
    return handlers[0]
