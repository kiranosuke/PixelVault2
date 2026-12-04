"""PixelVault — Flask-магазин и лаунчер мини-игр.

Запуск: python app.py  → http://127.0.0.1:5000
"""
import math
import os
import re
import secrets
import sqlite3
import time
from collections import defaultdict, deque
from datetime import timedelta
from functools import wraps

from flask import (
    Flask, flash, jsonify, redirect, render_template, request,
    session, url_for, abort, g,
)
from werkzeug.security import check_password_hash, generate_password_hash

from database import DatabaseManager
from patterns import (
    GameFactory, BasePrice, DiscountDecorator, TaxDecorator,
    PurchaseFacade, EventManager, DatabaseLogObserver,
    LaunchGameCommand, build_achievement_chain, TAX_PERCENT,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SECRET_FILE = os.path.join(BASE_DIR, ".secret_key")


def _secret_key() -> str:
    """Ключ сессии хранится в файле, чтобы не сбрасывать вход при перезапуске."""
    key = os.environ.get("PV_SECRET")
    if key:
        return key
    if os.path.exists(SECRET_FILE):
        with open(SECRET_FILE, "r", encoding="utf-8") as fp:
            return fp.read().strip()
    key = secrets.token_hex(32)
    with open(SECRET_FILE, "w", encoding="utf-8") as fp:
        fp.write(key)
    return key


app = Flask(__name__)
app.secret_key = _secret_key()
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(days=30),
    MAX_CONTENT_LENGTH=64 * 1024,
)

db = DatabaseManager()
db.init_db()
events = EventManager()
events.subscribe(DatabaseLogObserver())

CATEGORIES = [
    ("Puzzle", "Головоломки", "🧩"),
    ("Arcade", "Аркады", "👾"),
    ("Board", "Настольные", "♟️"),
    ("Strategy", "Стратегии", "🧠"),
    ("Action", "Экшен", "⚡"),
    ("Classic", "Классика", "🕹️"),
    ("Brain", "Для ума", "💡"),
    ("Simulation", "Симуляторы", "🚀"),
]
SORTS = {
    "new": "games.id DESC",
    "popular": "launches DESC, games.id DESC",
    "price_asc": "games.base_price ASC, games.id DESC",
    "price_desc": "games.base_price DESC, games.id DESC",
    "rating": "games.rating DESC, games.id DESC",
    "title": "games.title ASC",
}


# ------------------------------------------------------- infrastructure
def get_db() -> sqlite3.Connection:
    """Одно соединение на запрос; закрывается автоматически, даже при исключении."""
    if "db" not in g:
        g.db = db.connect()
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def csrf_token() -> str:
    token = session.get("_csrf")
    if not token:
        token = session["_csrf"] = secrets.token_hex(16)
    return token


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def protect_from_csrf():
    """Все POST-запросы обязаны нести токен сессии (защита от подделки форм)."""
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        expected = session.get("_csrf", "")
        if not expected or not secrets.compare_digest(sent, expected):
            flash("Сессия устарела — обновите страницу и повторите действие.", "error")
            return redirect(request.referrer or url_for("store"))
    return None


@app.after_request
def security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    return response


# Ограничение подбора пароля: не более 5 неудачных входов за 5 минут на пару IP+логин.
_FAILED_LOGINS: dict[str, deque] = defaultdict(deque)
LOGIN_WINDOW, LOGIN_LIMIT = 300, 5


def login_blocked(key: str) -> bool:
    attempts = _FAILED_LOGINS[key]
    now = time.monotonic()
    while attempts and now - attempts[0] > LOGIN_WINDOW:
        attempts.popleft()
    return len(attempts) >= LOGIN_LIMIT


# ----------------------------------------------------------------- helpers
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "username" not in session:
            flash("Войдите, чтобы продолжить.", "info")
            return redirect(url_for("login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("is_admin"):
            flash("Доступ только для администратора.", "error")
            return redirect(url_for("store"))
        return view(*args, **kwargs)
    return wrapped


def safe_next(target: str | None, default: str) -> str:
    if target and target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return default


def fetch_one(conn, sql: str, params=()):
    """fetchone() может вернуть None — здесь это всегда ошибка, а не тихий ноль."""
    row = conn.execute(sql, params).fetchone()
    if row is None:
        raise LookupError("Запись не найдена")
    return row


def scalar(conn, sql: str, params=()):
    """Безопасное получение первого столбца для COUNT/MAX и т.п."""
    row = conn.execute(sql, params).fetchone()
    return row[0] if row is not None else 0


def current_user_row(conn) -> sqlite3.Row | None:
    if "username" not in session:
        return None
    return conn.execute("SELECT * FROM users WHERE username = ?", (session["username"],)).fetchone()


@app.context_processor
def inject_common():
    """Шапка, подвал и счётчики одинаковы на всех страницах."""
    common = {
        "username": session.get("username"),
        "is_admin": session.get("is_admin", False),
        "user_balance": 0.0,
        "owned_count": 0,
        "categories": CATEGORIES,
    }
    if "username" in session:
        conn = get_db()
        user = current_user_row(conn)
        if user:
            common["user_balance"] = user["wallet_balance"]
            common["owned_count"] = scalar(
                conn, "SELECT COUNT(*) FROM library WHERE username = ?", (user["username"],)
            )
    return common


def price_details(row, tax: bool = True):
    """Цена через паттерн Decorator: скидка, затем налог."""
    component = BasePrice(row["base_price"])
    if row["discount_percent"] > 0:
        component = DiscountDecorator(component, row["discount_percent"])
    discounted = round(component.get_price(), 2)
    final = TaxDecorator(component, TAX_PERCENT).get_price() if tax else discounted
    return {"discounted": discounted, "final": final, "base": row["base_price"]}


def validation_error(form, field, label, pattern: str | None = None):
    value = (form.get(field) or "").strip()
    if not value:
        return None, f"Заполните поле «{label}»."
    if pattern and not re.fullmatch(pattern, value):
        return None, f"Некорректное значение поля «{label}»."
    return value, None


# ------------------------------------------------------------------- auth
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        remember = request.form.get("remember") == "on"

        throttle_key = f"{request.remote_addr}|{username.lower()}"
        if login_blocked(throttle_key):
            flash("Слишком много неудачных попыток. Подождите несколько минут.", "error")
            return render_template("login.html", next=request.form.get("next", "")), 429

        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()

        if user and check_password_hash(user["password"], password):
            _FAILED_LOGINS.pop(throttle_key, None)
            session.clear()
            session["username"] = user["username"]
            session["is_admin"] = bool(user["is_admin"])
            session.permanent = remember
            flash(f"С возвращением, {username}!", "success")
            return redirect(safe_next(request.form.get("next"), url_for("store")))
        _FAILED_LOGINS[throttle_key].append(time.monotonic())
        flash("Неверный логин или пароль.", "error")
    return render_template("login.html", next=request.args.get("next", ""))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""

        if len(username) < 3 or len(username) > 24:
            flash("Логин должен быть от 3 до 24 символов.", "error")
            return redirect(url_for("register"))
        if not re.fullmatch(r"[\w.\-]+", username):
            flash("Логин: только буквы, цифры, точка, дефис и подчёркивание.", "error")
            return redirect(url_for("register"))
        if len(password) < 4:
            flash("Пароль слишком короткий — минимум 4 символа.", "error")
            return redirect(url_for("register"))

        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (username, password, wallet_balance, is_admin) VALUES (?, ?, ?, 0)",
                (username, generate_password_hash(password), 25.0),
            )
            conn.commit()
            flash("Аккаунт создан! На вашем кошельке $25 — удачного шопинга.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Это имя пользователя уже занято.", "error")
            return redirect(url_for("register"))
    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Вы вышли из аккаунта.", "info")
    return redirect(url_for("login"))


# ------------------------------------------------------------------ store
@app.route("/")
def store():
    if "username" not in session:
        return redirect(url_for("login"))

    search = request.args.get("q", "").strip()
    genre = request.args.get("genre", "").strip()
    sort = request.args.get("sort", "new")
    if sort not in SORTS:
        sort = "new"
    mine = request.args.get("mine") == "1"
    on_sale = request.args.get("sale") == "1"

    conn = get_db()

    where, params = [], []
    if search:
        # экранирование вне f-строки: Python 3.11 не разрешает '\' внутри {...}
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        like = "%" + escaped + "%"
        where.append("(games.title LIKE ? ESCAPE '\\' OR games.description LIKE ? ESCAPE '\\')")
        params.extend([like, like])
    if genre in {c[0] for c in CATEGORIES}:
        where.append("games.genre LIKE ?")
        params.append(f"{genre}%")
    if mine:
        where.append("library.game_id IS NOT NULL")
    if on_sale:
        where.append("games.discount_percent > 0")

    sql = f"""
        SELECT games.*, COALESCE(st.launches, 0) AS launches,
               COALESCE(AVG(reviews.rating), games.rating) AS avg_rating,
               COUNT(reviews.id) AS review_count
        FROM games
        LEFT JOIN game_stats st ON st.game_id = games.id AND st.username = ?
        LEFT JOIN reviews ON reviews.game_id = games.id
        LEFT JOIN library ON library.game_id = games.id AND library.username = ?
        {('WHERE ' + ' AND '.join(where)) if where else ''}
        GROUP BY games.id
        ORDER BY {SORTS[sort]}
    """
    rows = conn.execute(sql, [session["username"], session["username"], *params]).fetchall()

    owned = {r["game_id"] for r in conn.execute(
        "SELECT game_id FROM library WHERE username = ?", (session["username"],))}
    favorites = {r["game_id"] for r in conn.execute(
        "SELECT game_id FROM favorites WHERE username = ?", (session["username"],))}
    logs = conn.execute("SELECT * FROM activity_logs ORDER BY id DESC LIMIT 6").fetchall()

    featured = conn.execute("""
        SELECT games.*, COALESCE(st.launches, 0) AS launches
        FROM games LEFT JOIN game_stats st
          ON st.game_id = games.id AND st.username = ?
        ORDER BY games.rating DESC, games.id DESC LIMIT 3
    """, (session["username"],)).fetchall()

    totals = fetch_one(conn, """
        SELECT COUNT(*) AS games_count,
               COALESCE(SUM(discount_percent > 0), 0) AS sale_count
        FROM games
    """)

    games_list = []
    for row in rows:
        game_obj = GameFactory.create_game(row)
        games_list.append({
            "obj": game_obj,
            "badge": game_obj.get_bonus_badge(),
            "price": price_details(row),
            "owned": row["id"] in owned,
            "favorite": row["id"] in favorites,
            "launches": row["launches"],
            "rating": round(row["avg_rating"] or row["rating"], 1),
            "review_count": row["review_count"],
            "is_new": row["release_year"] >= 2026,
        })

    featured_list = [{"obj": GameFactory.create_game(r), "launches": r["launches"]} for r in featured]

    return render_template(
        "store.html",
        games=games_list, featured=featured_list, logs=logs,
        search=search, genre_filter=genre, sort=sort, mine=mine, on_sale=on_sale,
        totals=totals,
    )


@app.route("/buy/<int:game_id>", methods=["POST"])
@login_required
def buy(game_id):
    payment = request.form.get("payment_method") or "wallet"
    if payment not in {"wallet", "card", "crypto"}:
        payment = "wallet"
    try:
        total = PurchaseFacade().buy_game(
            session["username"], game_id, payment,
            request.form.get("apply_tax") == "on",
        )
        flash(f"Покупка оформлена! Списано ${total:.2f}. Игра уже в библиотеке.", "success")
    except ValueError as err:
        flash(str(err), "error")
    return redirect(safe_next(request.form.get("next"), url_for("store")))


# ------------------------------------------------------------------- game
@app.route("/game/<int:game_id>")
@login_required
def game_detail(game_id):
    conn = get_db()
    row = conn.execute("""
        SELECT games.*, COALESCE(st.launches, 0) AS launches, st.last_played,
               COALESCE(AVG(reviews.rating), games.rating) AS avg_rating,
               COUNT(reviews.id) AS review_count
        FROM games
        LEFT JOIN game_stats st ON st.game_id = games.id AND st.username = ?
        LEFT JOIN reviews ON reviews.game_id = games.id
        WHERE games.id = ? GROUP BY games.id
    """, (session["username"], game_id)).fetchone()
    if not row:
        abort(404)

    owned = conn.execute("SELECT 1 FROM library WHERE username = ? AND game_id = ?",
                         (session["username"], game_id)).fetchone() is not None
    favorite = conn.execute("SELECT 1 FROM favorites WHERE username = ? AND game_id = ?",
                            (session["username"], game_id)).fetchone() is not None
    my_review = conn.execute("SELECT * FROM reviews WHERE username = ? AND game_id = ?",
                             (session["username"], game_id)).fetchone()
    reviews = conn.execute("""
        SELECT reviews.*, users.username FROM reviews
        JOIN users ON users.username = reviews.username
        WHERE reviews.game_id = ? ORDER BY reviews.id DESC LIMIT 10
    """, (game_id,)).fetchall()

    game_obj = GameFactory.create_game(row)
    return render_template(
        "game.html",
        game=game_obj, price=price_details(row), owned=owned, favorite=favorite,
        launches=row["launches"], last_played=row["last_played"],
        rating=round(row["avg_rating"] or row["rating"], 1),
        review_count=row["review_count"], reviews=reviews, my_review=my_review,
        badge=game_obj.get_bonus_badge(),
    )


@app.route("/game/<int:game_id>/review", methods=["POST"])
@login_required
def add_review(game_id):
    conn = get_db()
    owned = conn.execute("SELECT 1 FROM library WHERE username = ? AND game_id = ?",
                         (session["username"], game_id)).fetchone()
    game = conn.execute("SELECT title FROM games WHERE id = ?", (game_id,)).fetchone()
    if not game:
        abort(404)
    if not owned:
        flash("Отзыв могут оставлять только владельцы игры.", "error")
        return redirect(url_for("game_detail", game_id=game_id))

    try:
        rating = int(request.form.get("rating", 0))
        comment = (request.form.get("comment") or "").strip()
        if not 1 <= rating <= 5 or not comment:
            raise ValueError
        conn.execute("""
            INSERT INTO reviews (username, game_id, rating, comment)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(username, game_id) DO UPDATE SET
                rating = excluded.rating, comment = excluded.comment,
                created_at = CURRENT_TIMESTAMP
        """, (session["username"], game_id, rating, comment[:500]))
        conn.commit()
        flash("Спасибо! Ваш отзыв сохранён.", "success")
    except ValueError:
        flash("Поставьте оценку от 1 до 5 и напишите пару слов.", "error")
    return redirect(url_for("game_detail", game_id=game_id))


@app.route("/favorite/<int:game_id>", methods=["POST"])
@login_required
def toggle_favorite(game_id):
    conn = get_db()
    exists = conn.execute("SELECT 1 FROM favorites WHERE username = ? AND game_id = ?",
                          (session["username"], game_id)).fetchone()
    if exists:
        conn.execute("DELETE FROM favorites WHERE username = ? AND game_id = ?",
                     (session["username"], game_id))
        flash("Игра удалена из избранного.", "info")
    else:
        conn.execute("INSERT INTO favorites (username, game_id) VALUES (?, ?)",
                     (session["username"], game_id))
        flash("Игра добавлена в избранное 💜", "success")
    conn.commit()
    return redirect(safe_next(request.form.get("next"), url_for("store")))


# ---------------------------------------------------------------- library
@app.route("/library")
@login_required
def library():
    sort = request.args.get("sort", "recent")
    order = {
        "recent": "library.id DESC",
        "played": "COALESCE(st.launches, 0) DESC, library.id DESC",
        "title": "games.title ASC",
        "spent": "library.paid_price DESC",
    }.get(sort, "library.id DESC")

    conn = get_db()
    rows = conn.execute(f"""
        SELECT library.*, games.title, games.genre, games.edition, games.cover_url,
               games.controls, COALESCE(st.launches, 0) AS launches, st.last_played,
               CASE WHEN fav.game_id IS NOT NULL THEN 1 ELSE 0 END AS favorite
        FROM library
        JOIN games ON games.id = library.game_id
        LEFT JOIN game_stats st ON st.game_id = games.id AND st.username = library.username
        LEFT JOIN favorites fav ON fav.game_id = games.id AND fav.username = library.username
        WHERE library.username = ? ORDER BY {order}
    """, (session["username"],)).fetchall()
    stats = fetch_one(conn, """
        SELECT COUNT(*) AS owned, COALESCE(SUM(paid_price), 0) AS spent,
               COALESCE(SUM(st.launches), 0) AS launches
        FROM library
        LEFT JOIN game_stats st ON st.game_id = library.game_id AND st.username = library.username
        WHERE library.username = ?
    """, (session["username"],))
    favorites = scalar(conn, "SELECT COUNT(*) FROM favorites WHERE username = ?",
                       (session["username"],))

    return render_template("library.html", my_games=rows, stats=stats,
                           favorites=favorites, sort=sort)


@app.route("/launch/<int:game_id>", methods=["POST"])
@login_required
def launch_game(game_id):
    conn = get_db()
    game = conn.execute("""
        SELECT games.title, games.script_name FROM library
        JOIN games ON games.id = library.game_id
        WHERE library.username = ? AND games.id = ?
    """, (session["username"], game_id)).fetchone()
    if not game:
        flash("Сначала купите игру — тогда её можно запустить.", "error")
        return redirect(url_for("store"))

    try:
        LaunchGameCommand(game["script_name"], game["title"], session["username"]).execute()
        conn.execute("""
            INSERT INTO game_stats (username, game_id, launches, last_played)
            VALUES (?, ?, 1, CURRENT_TIMESTAMP)
            ON CONFLICT(username, game_id) DO UPDATE SET
                launches = launches + 1, last_played = CURRENT_TIMESTAMP
        """, (session["username"], game_id))
        conn.commit()
        flash(f"Запуск «{game['title']}»… Игра откроется отдельным окном.", "success")
    except (FileNotFoundError, OSError) as err:
        flash(str(err), "error")
    return redirect(url_for("library"))


# ----------------------------------------------------------- achievements
@app.route("/achievements")
@login_required
def achievements():
    conn = get_db()
    user = current_user_row(conn)
    name = session["username"]
    context = {
        "owned": scalar(conn, "SELECT COUNT(*) FROM library WHERE username = ?", (name,)),
        "purchases": scalar(conn, "SELECT COUNT(*) FROM library WHERE username = ?", (name,)),
        "spent": scalar(conn, "SELECT COALESCE(SUM(paid_price), 0) FROM library WHERE username = ?", (name,)),
        "launches": scalar(conn, "SELECT COALESCE(SUM(launches), 0) FROM game_stats WHERE username = ?", (name,)),
        "favorites": scalar(conn, "SELECT COUNT(*) FROM favorites WHERE username = ?", (name,)),
        "reviews": scalar(conn, "SELECT COUNT(*) FROM reviews WHERE username = ?", (name,)),
        "balance": user["wallet_balance"] if user else 0.0,
    }
    unlocked = build_achievement_chain().handle(context, [])
    return render_template("achievements.html", achievements=unlocked, context=context)


# ------------------------------------------------------------------ admin
@app.route("/admin", methods=["GET", "POST"])
@login_required
@admin_required
def admin():
    conn = get_db()
    if request.method == "POST":
        action = request.form.get("action")

        if action == "add_funds":
            target = (request.form.get("username") or "").strip()
            try:
                amount = float(request.form.get("amount", ""))
                if not 0 < amount <= 100000 or not target:
                    raise ValueError
                changed = conn.execute(
                    "UPDATE users SET wallet_balance = wallet_balance + ? WHERE username = ?",
                    (amount, target)).rowcount
                if not changed:
                    raise LookupError
                conn.commit()
                events.notify(f"Админ начислил ${amount:.2f} игроку '{target}'")
                flash(f"Игроку {target} начислено ${amount:.2f}.", "success")
            except ValueError:
                flash("Введите сумму от $0.01 до $100000.", "error")
            except LookupError:
                flash("Игрок с таким логином не найден.", "error")

        elif action in {"add_game", "edit_game"}:
            game_id = request.form.get("game_id", "")
            title, error = validation_error(request.form, "title", "Название")
            genre, error2 = validation_error(request.form, "genre", "Жанр")
            error = error or error2
            edition = request.form.get("edition", "Standard")
            if edition not in {"Standard", "Deluxe", "Indie"}:
                error = error or "Выберите корректное издание."
            script, error2 = validation_error(
                request.form, "script_name", "Файл игры",
                r"[A-Za-z0-9_./-]+\.py",
            )
            error = error or error2
            if script and (".." in script or script.startswith("/")):
                error = error or "Путь к файлу игры должен быть внутри games_repo/."
            description, error2 = validation_error(request.form, "description", "Описание")
            error = error or error2

            try:
                price = float(request.form.get("base_price", ""))
                discount = int(request.form.get("discount_percent", 0) or 0)
                year = int(request.form.get("release_year", 2026) or 2026)
                if not math.isfinite(price) or price < 0 or price > 10000 or not 0 <= discount <= 95:
                    raise ValueError
            except ValueError:
                error = error or "Проверьте цену (0–10000) и скидку (0–95 %)."
                price, discount, year = 0, 0, 2026

            cover_url = (request.form.get("cover_url") or "").strip() or "/static/covers/default.svg"
            if not (cover_url.startswith("/static/") or cover_url.startswith("https://")):
                error = error or "Обложка: локальный путь /static/… или https://…"

            if error:
                flash(error, "error")
            elif action == "add_game":
                conn.execute("""
                    INSERT INTO games (title, genre, edition, base_price, discount_percent,
                                       script_name, cover_url, description, controls, release_year, rating)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (title, genre, edition, price, discount, script, cover_url, description,
                      request.form.get("controls", "")[:200], year, 4.5))
                conn.commit()
                events.notify(f"В магазин добавлена игра «{title}»")
                flash(f"Игра «{title}» опубликована!", "success")
            else:
                changed = conn.execute("""
                    UPDATE games SET title=?, genre=?, edition=?, base_price=?, discount_percent=?,
                                      script_name=?, cover_url=?, description=?, controls=?,
                                      release_year=? WHERE id=?
                """, (title, genre, edition, price, discount, script, cover_url, description,
                      request.form.get("controls", "")[:200], year, game_id)).rowcount
                conn.commit()
                events.notify(f"Карточка игры «{title}» обновлена")
                flash("Карточка игры обновлена.", "success" if changed else "error")

        return redirect(url_for("admin"))

    games = conn.execute("SELECT * FROM games ORDER BY id DESC").fetchall()
    edit_id = request.args.get("edit", type=int)
    edit_game = next((g for g in games if g["id"] == edit_id), None)
    users = conn.execute("""
        SELECT users.*, COUNT(library.id) AS owned,
               COALESCE(SUM(library.paid_price), 0) AS spent
        FROM users LEFT JOIN library ON library.username = users.username
        GROUP BY users.id ORDER BY users.id
    """).fetchall()
    totals = fetch_one(conn, """
        SELECT (SELECT COUNT(*) FROM users) AS users,
               (SELECT COUNT(*) FROM games) AS games,
               (SELECT COUNT(*) FROM library) AS sales,
               (SELECT COALESCE(SUM(paid_price), 0) FROM library) AS revenue,
               (SELECT COUNT(*) FROM activity_logs) AS events
    """)
    logs = conn.execute("SELECT * FROM activity_logs ORDER BY id DESC LIMIT 8").fetchall()
    return render_template("admin.html", games=games, users=users, totals=totals, logs=logs,
                           edit_game=edit_game)


@app.route("/admin/game/<int:game_id>/edit")
@login_required
@admin_required
def edit_game_form(game_id):
    """Предзаполнение формы редактирования через query-параметры не нужно:
    админка использует одну форму с данными выбранной игры."""
    return redirect(url_for("admin", edit=game_id))


@app.route("/admin/delete/<int:game_id>", methods=["POST"])
@login_required
@admin_required
def delete_game(game_id):
    conn = get_db()
    row = conn.execute("SELECT title FROM games WHERE id = ?", (game_id,)).fetchone()
    if row:
        conn.execute("DELETE FROM games WHERE id = ?", (game_id,))
        conn.commit()
        events.notify(f"Админ удалил игру «{row['title']}»")
        flash(f"Игра «{row['title']}» удалена из каталога.", "info")
    return redirect(url_for("admin"))


# --------------------------------------------------------------- misc
@app.route("/health")
def health():
    conn = get_db()
    count = scalar(conn, "SELECT COUNT(*) FROM games")
    return jsonify({"status": "ok", "games": count})


@app.errorhandler(404)
def not_found(_error):
    flash("Страница не найдена.", "error")
    return redirect(url_for("store"))


if __name__ == "__main__":
    app.run(
        host=os.environ.get("PV_HOST", "127.0.0.1"),  # 0.0.0.0 — только осознанно: у админа пароль по умолчанию
        port=int(os.environ.get("PV_PORT", 5000)),
        debug=os.environ.get("PV_DEBUG") == "1",
    )
