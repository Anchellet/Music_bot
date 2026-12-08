"""База данных SQLite: пользователи, история, избранное, кэш, плейлисты, язык."""
import datetime
import os
import random
import re
import sqlite3
import tempfile
import threading

from config import BOT_USERNAME, DB_FILE, DB_WAL, MAX_PLAYLISTS, MAX_PLAYLIST_TRACKS
from helpers import _norm, now_str
from state import SynchronizedDict
from texts import DEFAULT_LANG, TEXTS, tl


user_langs = {}          # user_id -> язык (кэш настоящих значений из базы)


def get_lang(user_id):
    lang = user_langs.get(user_id)
    if lang:
        return lang
    try:
        row = db("SELECT lang FROM users WHERE user_id = ?", (user_id,), "one")
    except Exception:
        return DEFAULT_LANG
    if row and row[0] in TEXTS:
        user_langs[user_id] = row[0]
        return row[0]
    return DEFAULT_LANG


def tr(user_id, key, **kw):
    return tl(get_lang(user_id), key, **kw)


def guess_lang(code):
    code = (code or '').lower()
    if code.startswith('uk'):
        return 'uk'
    if not code or code.split('-')[0] in ('ru', 'be', 'kk', 'ky', 'tg', 'uz', 'az', 'hy', 'ka', 'tk', 'mo'):
        return 'ru'
    return 'en'


def ensure_lang(user_id, lang_code):
    """Язык берём из настроек Telegram один раз; потом человек меняет его сам."""
    if user_id in user_langs:
        return
    row = db("SELECT lang FROM users WHERE user_id = ?", (user_id,), "one")
    if row and row[0] in TEXTS:
        user_langs[user_id] = row[0]
        return
    lang = guess_lang(lang_code)
    db("UPDATE users SET lang = ? WHERE user_id = ?", (lang, user_id))
    user_langs[user_id] = lang


def set_lang(user_id, lang):
    if lang in TEXTS:
        db("UPDATE users SET lang = ? WHERE user_id = ?", (lang, user_id))
        user_langs[user_id] = lang


_local = threading.local()


def _open_conn():
    conn = sqlite3.connect(DB_FILE, timeout=10)
    try:
        wal = False
        if DB_WAL:
            wal = str(conn.execute("PRAGMA journal_mode=WAL").fetchone()[0]).lower() == "wal"
        if wal:
            conn.execute("PRAGMA synchronous=NORMAL")      # в режиме WAL это безопасно и заметно быстрее
        conn.execute("PRAGMA busy_timeout=10000")
        conn.execute("PRAGMA cache_size=-1000")            # не больше ~1 МБ кэша на соединение
    except sqlite3.Error as e:
        print(f"[БАЗА] настройка соединения: {e}")
    return conn


def _conn():
    """Одно постоянное соединение на поток: не открываем и не закрываем базу на каждый запрос."""
    conn = getattr(_local, 'conn', None)
    if conn is None or getattr(_local, 'path', None) != DB_FILE:
        conn = _open_conn()
        _local.conn, _local.path = conn, DB_FILE
    return conn


def _drop_conn():
    conn = getattr(_local, 'conn', None)
    _local.conn = None
    if conn is not None:
        try:
            conn.close()
        except Exception:
            pass


def db(sql, params=(), fetch=None):
    for attempt in (1, 2):
        conn = _conn()
        try:
            cur = conn.execute(sql, params)
            if fetch == "all":
                result = cur.fetchall()
            elif fetch == "one":
                result = cur.fetchone()
            else:
                result = None
            conn.commit()
            return result
        except (sqlite3.ProgrammingError, sqlite3.OperationalError) as e:
            try:
                conn.rollback()
            except Exception:
                pass
            if attempt == 2 or "locked" in str(e):
                raise
            _drop_conn()                                   # соединение сломалось (например, файл подменили): открываем заново


def db_write(sql, params=()):
    """Запись с возвратом числа изменённых строк."""
    conn = _conn()
    cur = conn.execute(sql, params)
    conn.commit()
    return cur.rowcount


def init_db():
    db("CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY, user_id INTEGER, query TEXT)")
    db("CREATE TABLE IF NOT EXISTS favorites (id INTEGER PRIMARY KEY, user_id INTEGER, query TEXT)")
    db("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, username TEXT, join_date TEXT)")
    db("CREATE TABLE IF NOT EXISTS inline_cache (query TEXT PRIMARY KEY, file_id TEXT, title TEXT, performer TEXT)")
    # кэш уже скачанных треков: повторная отправка мгновенная, без скачивания
    db("CREATE TABLE IF NOT EXISTS track_cache (key TEXT PRIMARY KEY, file_id TEXT, title TEXT, performer TEXT)")
    # данные треков под кнопками: переживают перезапуск бота
    db("""CREATE TABLE IF NOT EXISTS user_tracks (
            user_id INTEGER, msg_id INTEGER, file_id TEXT, thumb_id TEXT, title TEXT, performer TEXT,
            PRIMARY KEY (user_id, msg_id))""")
    # миграция: время записи в истории
    columns = [row[1] for row in db("PRAGMA table_info(history)", fetch="all")]
    if "ts" not in columns:
        db("ALTER TABLE history ADD COLUMN ts TEXT")
    db("CREATE INDEX IF NOT EXISTS idx_history_user ON history(user_id)")
    db("CREATE INDEX IF NOT EXISTS idx_history_query ON history(query)")
    db("CREATE INDEX IF NOT EXISTS idx_fav_user ON favorites(user_id)")
    fav_columns = [row[1] for row in db("PRAGMA table_info(favorites)", fetch="all")]
    for column in ("file_id", "title", "performer"):          # теперь в избранном хранится сам трек, а не только запрос
        if column not in fav_columns:
            db(f"ALTER TABLE favorites ADD COLUMN {column} TEXT")
    # переходы по рекламным ссылкам: один пользователь учитывается один раз на ссылку
    db("""CREATE TABLE IF NOT EXISTS ref_joins (
            user_id INTEGER, code TEXT, ts TEXT, is_new INTEGER,
            PRIMARY KEY (user_id, code))""")
    db("CREATE INDEX IF NOT EXISTS idx_ref_code ON ref_joins(code)")
    # язык пользователя
    user_columns = [row[1] for row in db("PRAGMA table_info(users)", fetch="all")]
    if "lang" not in user_columns:
        db("ALTER TABLE users ADD COLUMN lang TEXT")
    # плейлисты: chat_id пустой у личных, у общих плейлистов групп там id группы
    db("""CREATE TABLE IF NOT EXISTS playlists (
            id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER, chat_id INTEGER, name TEXT, ts TEXT)""")
    db("""CREATE TABLE IF NOT EXISTS playlist_tracks (
            id INTEGER PRIMARY KEY AUTOINCREMENT, playlist_id INTEGER, file_id TEXT,
            title TEXT, performer TEXT, added_by INTEGER, ts TEXT)""")
    db("CREATE INDEX IF NOT EXISTS idx_pl_owner ON playlists(owner_id)")
    db("CREATE INDEX IF NOT EXISTS idx_pl_chat ON playlists(chat_id)")
    db("CREATE INDEX IF NOT EXISTS idx_pl_tracks ON playlist_tracks(playlist_id)")
    # достижения и счётчики действий
    db("CREATE TABLE IF NOT EXISTS achievements (user_id INTEGER, code TEXT, ts TEXT, PRIMARY KEY (user_id, code))")
    db("CREATE TABLE IF NOT EXISTS counters (user_id INTEGER, key TEXT, value INTEGER DEFAULT 0, PRIMARY KEY (user_id, key))")
    # подписки на новинки исполнителей (id исполнителя в Deezer)
    db("""CREATE TABLE IF NOT EXISTS subscriptions (
            user_id INTEGER, artist_id INTEGER, name TEXT, since TEXT, PRIMARY KEY (user_id, artist_id))""")
    db("CREATE TABLE IF NOT EXISTS seen_releases (user_id INTEGER, album_id INTEGER, PRIMARY KEY (user_id, album_id))")
    # журнал поисковых запросов: на нём строятся предложения «что послушать»
    db("CREATE TABLE IF NOT EXISTS search_log (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, query TEXT, ts TEXT)")
    db("CREATE INDEX IF NOT EXISTS idx_search_user ON search_log(user_id)")
    # статистика, чаты, викторина
    db("CREATE TABLE IF NOT EXISTS daily_activity (day TEXT, user_id INTEGER, PRIMARY KEY (day, user_id))")
    db("CREATE TABLE IF NOT EXISTS errors_log (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, place TEXT, message TEXT)")
    db("CREATE INDEX IF NOT EXISTS idx_errors_ts ON errors_log(ts)")
    db("""CREATE TABLE IF NOT EXISTS chats (
            chat_id INTEGER PRIMARY KEY, title TEXT, chat_type TEXT, first_seen TEXT, last_seen TEXT)""")
    db("""CREATE TABLE IF NOT EXISTS chat_settings (
            chat_id INTEGER PRIMARY KEY, quiz_enabled INTEGER DEFAULT 0, quiz_every INTEGER DEFAULT 6,
            quiz_next REAL DEFAULT 0, lang TEXT, fails INTEGER DEFAULT 0)""")
    # премиум-эмодзи: карта «обычное -> премиум» и общие настройки
    db("CREATE TABLE IF NOT EXISTS emoji_map (emoji TEXT PRIMARY KEY, custom_id TEXT, pack TEXT)")
    db("CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT)")
    db("CREATE TABLE IF NOT EXISTS quiz_cache (key TEXT PRIMARY KEY, data TEXT, ts REAL)")      # кэш песен для викторины
    db("CREATE TABLE IF NOT EXISTS emoji_alts (emoji TEXT, custom_id TEXT, pack TEXT, ord INTEGER, PRIMARY KEY (emoji, custom_id))")
    db("""CREATE TABLE IF NOT EXISTS quiz_scores (
            chat_id INTEGER, user_id INTEGER, name TEXT, points INTEGER DEFAULT 0, wins INTEGER DEFAULT 0,
            PRIMARY KEY (chat_id, user_id))""")
    # сезоны викторины (неделя = сезон): очки отдельно по каждому сезону
    db("""CREATE TABLE IF NOT EXISTS quiz_season_scores (
            season TEXT, chat_id INTEGER, user_id INTEGER, name TEXT, points INTEGER DEFAULT 0, wins INTEGER DEFAULT 0,
            PRIMARY KEY (season, chat_id, user_id))""")
    # дуэли: s - счёт, t - суммарное время ответов, i - сколько вопросов пройдено, q - когда отправлен текущий вопрос (0, если нет),
    # f - доиграл ли, m - id сообщения с текущим вопросом; цифра 1 или 2 в конце - игрок
    db("""CREATE TABLE IF NOT EXISTS duels (
            id INTEGER PRIMARY KEY AUTOINCREMENT, p1 INTEGER, p1_name TEXT, p2 INTEGER, p2_name TEXT,
            status TEXT, ts REAL, data TEXT,
            s1 INTEGER DEFAULT 0, s2 INTEGER DEFAULT 0, t1 REAL DEFAULT 0, t2 REAL DEFAULT 0,
            i1 INTEGER DEFAULT 0, i2 INTEGER DEFAULT 0, q1 REAL DEFAULT 0, q2 REAL DEFAULT 0,
            f1 INTEGER DEFAULT 0, f2 INTEGER DEFAULT 0, m1 INTEGER, m2 INTEGER)""")
    db("CREATE INDEX IF NOT EXISTS idx_duels_status ON duels(status)")


_known_users = {}          # user_id -> username: если не изменился, запись в базу не нужна


def reset_caches():
    """Сбрасывает кэши после восстановления базы из копии."""
    _known_users.clear()
    user_langs.clear()
    _active_today['day'] = None


def add_user(user_id, username, lang_code=None):
    if user_id not in _known_users or _known_users[user_id] != username:
        date = datetime.datetime.now().strftime("%Y-%m-%d")
        db("INSERT INTO users (user_id, username, join_date) VALUES (?, ?, ?) "
           "ON CONFLICT(user_id) DO UPDATE SET username = excluded.username", (user_id, username, date))
        if len(_known_users) > 50000:
            _known_users.clear()
        _known_users[user_id] = username
    if lang_code is not None:
        ensure_lang(user_id, lang_code)
    touch_activity(user_id)


_active_today = {'day': None, 'ids': set()}


def touch_activity(user_id):
    """Помечает, что человек сегодня что-то делал (для статистики активных)."""
    day = datetime.datetime.now().strftime("%Y-%m-%d")
    if _active_today['day'] != day:
        _active_today['day'], _active_today['ids'] = day, set()
    if user_id in _active_today['ids']:
        return
    _active_today['ids'].add(user_id)
    db("INSERT OR IGNORE INTO daily_activity (day, user_id) VALUES (?, ?)", (day, user_id))


def get_recent_errors(limit=5):
    """Return a bounded list of recent error log records for admin diagnostics."""
    limit = max(1, min(int(limit), 20))
    return db("SELECT ts, place, message FROM errors_log ORDER BY id DESC LIMIT ?", (limit,), "all")


def log_error(place, message):
    db("INSERT INTO errors_log (ts, place, message) VALUES (?, ?, ?)", (now_str(), place[:80], message[:300]))
    db("DELETE FROM errors_log WHERE id NOT IN (SELECT id FROM errors_log ORDER BY id DESC LIMIT 500)")


def touch_chat(chat):
    """Запоминает группу, где бот что-то делал (для статистики и викторин)."""
    if chat is None or getattr(chat, 'type', 'private') == 'private':
        return
    db("INSERT INTO chats (chat_id, title, chat_type, first_seen, last_seen) VALUES (?, ?, ?, ?, ?) "
       "ON CONFLICT(chat_id) DO UPDATE SET title = excluded.title, last_seen = excluded.last_seen",
       (chat.id, (getattr(chat, 'title', None) or '')[:100], chat.type, now_str(), now_str()))


def get_chat_settings(chat_id):
    row = db("SELECT quiz_enabled, quiz_every, quiz_next, lang, fails FROM chat_settings WHERE chat_id = ?", (chat_id,), "one")
    if not row:
        return {'quiz_enabled': 0, 'quiz_every': 6, 'quiz_next': 0.0, 'lang': None, 'fails': 0}
    return {'quiz_enabled': row[0], 'quiz_every': row[1], 'quiz_next': row[2], 'lang': row[3], 'fails': row[4]}


def set_chat_settings(chat_id, **values):
    db("INSERT OR IGNORE INTO chat_settings (chat_id) VALUES (?)", (chat_id,))
    for key, value in values.items():
        assert key in ('quiz_enabled', 'quiz_every', 'quiz_next', 'lang', 'fails')
        db(f"UPDATE chat_settings SET {key} = ? WHERE chat_id = ?", (value, chat_id))


def add_quiz_points(chat_id, user_id, name, points, win=1):
    db("INSERT INTO quiz_scores (chat_id, user_id, name, points, wins) VALUES (?, ?, ?, ?, ?) "
       "ON CONFLICT(chat_id, user_id) DO UPDATE SET points = points + excluded.points, wins = wins + excluded.wins, "
       "name = excluded.name", (chat_id, user_id, (name or '')[:40], points, win))
    db("INSERT INTO quiz_season_scores (season, chat_id, user_id, name, points, wins) VALUES (?, ?, ?, ?, ?, ?) "
       "ON CONFLICT(season, chat_id, user_id) DO UPDATE SET points = points + excluded.points, wins = wins + excluded.wins, "
       "name = excluded.name", (season_key(), chat_id, user_id, (name or '')[:40], points, win))


def quiz_top(chat_id=None, limit=10):
    """Рейтинг: по одному чату или (chat_id=None) по всем чатам вместе."""
    if chat_id is None:
        return db("SELECT user_id, MAX(name), SUM(points), SUM(wins) FROM quiz_scores GROUP BY user_id "
                  "ORDER BY SUM(points) DESC LIMIT ?", (limit,), "all")
    return db("SELECT user_id, name, points, wins FROM quiz_scores WHERE chat_id = ? ORDER BY points DESC LIMIT ?",
              (chat_id, limit), "all")


def season_key(day=None):
    """Сезон викторины = неделя (с понедельника): ключ вида 2026-W50."""
    iso = (day or datetime.date.today()).isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def season_bounds(key=None):
    """(понедельник, воскресенье) сезона."""
    year, week = (key or season_key()).split("-W")
    start = datetime.date.fromisocalendar(int(year), int(week), 1)
    return start, start + datetime.timedelta(days=6)


def season_top(chat_id=None, season=None, limit=10):
    """Рейтинг сезона: по одной группе или (chat_id=None) по всем игрокам вместе."""
    season = season or season_key()
    if chat_id is None:
        return db("SELECT user_id, MAX(name), SUM(points), SUM(wins) FROM quiz_season_scores WHERE season = ? "
                  "GROUP BY user_id HAVING SUM(points) > 0 ORDER BY SUM(points) DESC, SUM(wins) DESC LIMIT ?",
                  (season, limit), "all")
    return db("SELECT user_id, name, points, wins FROM quiz_season_scores WHERE season = ? AND chat_id = ? AND points > 0 "
              "ORDER BY points DESC, wins DESC LIMIT ?", (season, chat_id, limit), "all")


def season_place(user_id, chat_id=None, season=None):
    """(место, очки, всего игроков) в рейтинге сезона или None, если человек ещё не играл."""
    season = season or season_key()
    if chat_id is None:
        own = db("SELECT SUM(points) FROM quiz_season_scores WHERE season = ? AND user_id = ?", (season, user_id), "one")
        points = own[0] if own and own[0] else 0
        if points <= 0:
            return None
        better = db("SELECT COUNT(*) FROM (SELECT user_id FROM quiz_season_scores WHERE season = ? GROUP BY user_id "
                    "HAVING SUM(points) > ?)", (season, points), "one")[0]
        total = db("SELECT COUNT(*) FROM (SELECT user_id FROM quiz_season_scores WHERE season = ? GROUP BY user_id "
                   "HAVING SUM(points) > 0)", (season,), "one")[0]
    else:
        own = db("SELECT points FROM quiz_season_scores WHERE season = ? AND chat_id = ? AND user_id = ?",
                 (season, chat_id, user_id), "one")
        points = own[0] if own and own[0] else 0
        if points <= 0:
            return None
        better = db("SELECT COUNT(*) FROM quiz_season_scores WHERE season = ? AND chat_id = ? AND points > ?",
                    (season, chat_id, points), "one")[0]
        total = db("SELECT COUNT(*) FROM quiz_season_scores WHERE season = ? AND chat_id = ? AND points > 0",
                   (season, chat_id), "one")[0]
    return better + 1, points, total


def get_kv(key, default=None):
    row = db("SELECT value FROM kv WHERE key = ?", (key,), "one")
    return row[0] if row else default


def set_kv(key, value):
    db("INSERT INTO kv (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, str(value)))


def get_counter(user_id, key):
    row = db("SELECT value FROM counters WHERE user_id = ? AND key = ?", (user_id, key), "one")
    return row[0] if row else 0


def add_counter(user_id, key, amount=1):
    db("INSERT INTO counters (user_id, key, value) VALUES (?, ?, ?) "
       "ON CONFLICT(user_id, key) DO UPDATE SET value = value + excluded.value", (user_id, key, amount))


def get_all_users():
    return [row[0] for row in db("SELECT user_id FROM users", fetch="all")]


# ---------- рекламные ссылки ----------
REF_CODE_RE = re.compile(r'^[A-Za-z0-9_-]{1,64}$')


def bot_link(code=None):
    base = f"https://t.me/{BOT_USERNAME.lstrip('@')}"
    return f"{base}?start={code}" if code else base


def make_ref_code(name):
    """Название кампании -> безопасный код для ссылки (латиница, цифры, _ и -)."""
    code = re.sub(r'[^A-Za-z0-9_-]+', '_', (name or '').strip()).strip('_')
    return code[:64]


def record_ref(user_id, code, is_new):
    db("INSERT OR IGNORE INTO ref_joins (user_id, code, ts, is_new) VALUES (?, ?, ?, ?)",
       (user_id, code, now_str(), 1 if is_new else 0))


def ref_summary():
    """[(код, всего зашло, из них новых, из них что-то скачивали/искали)]"""
    return db("""SELECT r.code, COUNT(*), SUM(r.is_new),
                        SUM(CASE WHEN EXISTS (SELECT 1 FROM history h WHERE h.user_id = r.user_id) THEN 1 ELSE 0 END)
                 FROM ref_joins r GROUP BY r.code ORDER BY MAX(r.ts) DESC""", fetch="all")


def ref_users(code):
    """[(user_id, username, время, новый?, запросов)] по одной ссылке."""
    return db("""SELECT r.user_id, u.username, r.ts, r.is_new,
                        (SELECT COUNT(*) FROM history h WHERE h.user_id = r.user_id)
                 FROM ref_joins r LEFT JOIN users u ON u.user_id = r.user_id
                 WHERE r.code = ? ORDER BY r.ts DESC""", (code,), "all")


def save_to_history(user_id, query):
    db("INSERT INTO history (user_id, query, ts) VALUES (?, ?, ?)", (user_id, query, now_str()))


def save_search(user_id, query):
    db("INSERT INTO search_log (user_id, query, ts) VALUES (?, ?, ?)", (user_id, query[:150], now_str()))
    if random.random() < 0.1:                                  # чистим старое не при каждом поиске, а примерно раз в десять
        db("DELETE FROM search_log WHERE user_id = ? AND id NOT IN "
           "(SELECT id FROM search_log WHERE user_id = ? ORDER BY id DESC LIMIT 100)", (user_id, user_id))


def get_stats(user_id):
    return db("SELECT COUNT(*) FROM history WHERE user_id = ?", (user_id,), "one")[0]


def get_history(user_id):
    rows = db("SELECT query FROM history WHERE user_id = ? ORDER BY id DESC LIMIT 10", (user_id,), "all")
    return [row[0] for row in rows]


def add_to_favorites(user_id, query, file_id=None, title=None, performer=None):
    """Добавляет песню. Возвращает False, если она уже была (при этом дописываем file_id, если его не хватало)."""
    row = db("SELECT id, file_id FROM favorites WHERE user_id = ? AND query = ?", (user_id, query), "one")
    if row:
        if file_id and not row[1]:
            db("UPDATE favorites SET file_id = ?, title = ?, performer = ? WHERE id = ?", (file_id, title, performer, row[0]))
        return False
    db("INSERT INTO favorites (user_id, query, file_id, title, performer) VALUES (?, ?, ?, ?, ?)",
       (user_id, query, file_id, title, performer))
    return True


def get_favorites(user_id):
    rows = db("SELECT query FROM favorites WHERE user_id = ? ORDER BY id DESC LIMIT 30", (user_id,), "all")
    return [row[0] for row in rows]


def count_favorites(user_id):
    return db("SELECT COUNT(*) FROM favorites WHERE user_id = ?", (user_id,), "one")[0]


def favorites_page(user_id, offset, limit):
    return db("SELECT id, query, file_id, title, performer FROM favorites WHERE user_id = ? ORDER BY id DESC LIMIT ? OFFSET ?",
              (user_id, limit, offset), "all")


def favorites_all(user_id, limit=500):
    return favorites_page(user_id, 0, limit)


def get_favorite(fav_id, user_id):
    return db("SELECT id, query, file_id, title, performer FROM favorites WHERE id = ? AND user_id = ?", (fav_id, user_id), "one")


def delete_favorite(fav_id, user_id):
    db("DELETE FROM favorites WHERE id = ? AND user_id = ?", (fav_id, user_id))


def set_favorite_file(fav_id, file_id, title, performer):
    db("UPDATE favorites SET file_id = ?, title = COALESCE(?, title), performer = COALESCE(?, performer) WHERE id = ?",
       (file_id, title, performer, fav_id))


def clear_favorites(user_id):
    db("DELETE FROM favorites WHERE user_id = ?", (user_id,))


def rename_playlist(user_id, pid, name):
    return db_write("UPDATE playlists SET name = ? WHERE id = ? AND owner_id = ? AND chat_id IS NULL", (name[:40], pid, user_id)) > 0


def get_global_top():
    return db("SELECT query, COUNT(*) AS c FROM history GROUP BY query ORDER BY c DESC LIMIT 5", fetch="all")


def get_join_date(user_id):
    row = db("SELECT join_date FROM users WHERE user_id = ?", (user_id,), "one")
    return row[0] if row and row[0] else "—"


def save_inline_cache(query, file_id, title, performer):
    db("INSERT OR REPLACE INTO inline_cache (query, file_id, title, performer) VALUES (?, ?, ?, ?)",
       (query.lower(), file_id, title, performer))


def search_inline_cache(query, limit=5):
    words = query.lower().split()
    if not words:
        return []
    where = " AND ".join(["instr(query, ?) > 0"] * len(words))
    return db(f"SELECT rowid, file_id, title, performer FROM inline_cache WHERE {where} LIMIT ?",
              (*words, limit), "all")


def get_cached_track(key):
    return db("SELECT file_id FROM track_cache WHERE key = ?", (key,), "one")


def save_cached_track(key, file_id, title, performer):
    db("INSERT OR REPLACE INTO track_cache (key, file_id, title, performer) VALUES (?, ?, ?, ?)",
       (key, file_id, title, performer))


def save_user_track(user_id, msg_id, data):
    db("INSERT OR REPLACE INTO user_tracks (user_id, msg_id, file_id, thumb_id, title, performer) "
       "VALUES (?, ?, ?, ?, ?, ?)",
       (user_id, msg_id, data['file_id'], data.get('thumb_id'), data['title'], data['performer']))
    # храним у каждого человека только последние 50 треков
    db("DELETE FROM user_tracks WHERE user_id = ? AND rowid NOT IN "
       "(SELECT rowid FROM user_tracks WHERE user_id = ? ORDER BY rowid DESC LIMIT 50)", (user_id, user_id))


def load_user_track(user_id, msg_id):
    row = db("SELECT file_id, thumb_id, title, performer FROM user_tracks WHERE user_id = ? AND msg_id = ?",
             (user_id, msg_id), "one")
    if not row:
        return None
    return {'file_id': row[0], 'thumb_id': row[1], 'title': row[2], 'performer': row[3], 'msg_id': msg_id}


def delete_user_track(user_id, msg_id):
    db("DELETE FROM user_tracks WHERE user_id = ? AND msg_id = ?", (user_id, msg_id))


def get_total_stats():
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    users = db("SELECT COUNT(*) FROM users", fetch="one")[0]
    tracks = db("SELECT COUNT(*) FROM history", fetch="one")[0]
    new_today = db("SELECT COUNT(*) FROM users WHERE join_date = ?", (today,), "one")[0]
    tracks_today = db("SELECT COUNT(*) FROM history WHERE ts >= ?", (today,), "one")[0]
    return users, tracks, new_today, tracks_today


def backup_db_copy():
    """Безопасная копия базы (через встроенный backup SQLite)."""
    dst = os.path.join(tempfile.gettempdir(), "music_bot_backup.db")
    src_conn = sqlite3.connect(DB_FILE)
    dst_conn = sqlite3.connect(dst)
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()
    return dst


def db_insert(sql, params=()):
    conn = _conn()
    cur = conn.execute(sql, params)
    conn.commit()
    return cur.lastrowid


def pl_row(pid):
    row = db("SELECT id, owner_id, chat_id, name FROM playlists WHERE id = ?", (pid,), "one")
    return {'id': row[0], 'owner_id': row[1], 'chat_id': row[2], 'name': row[3]} if row else None


def user_playlists(user_id):
    return db("SELECT p.id, p.name, (SELECT COUNT(*) FROM playlist_tracks t WHERE t.playlist_id = p.id) "
              "FROM playlists p WHERE p.owner_id = ? AND p.chat_id IS NULL ORDER BY p.id", (user_id,), "all")


def create_playlist(user_id, name):
    if len(user_playlists(user_id)) >= MAX_PLAYLISTS:
        return None
    return db_insert("INSERT INTO playlists (owner_id, chat_id, name, ts) VALUES (?, NULL, ?, ?)",
                     (user_id, name[:40], now_str()))


def group_playlist(chat_id, creator_id):
    row = db("SELECT id FROM playlists WHERE chat_id = ?", (chat_id,), "one")
    if row:
        return row[0]
    return db_insert("INSERT INTO playlists (owner_id, chat_id, name, ts) VALUES (?, ?, ?, ?)",
                     (creator_id, chat_id, "group", now_str()))


def playlist_tracks(pid):
    return db("SELECT id, file_id, title, performer, added_by FROM playlist_tracks WHERE playlist_id = ? ORDER BY id",
              (pid,), "all")


def add_track_to_playlist(pid, file_id, title, performer, added_by):
    """Возвращает 'ok', 'dup' или 'full'."""
    rows = playlist_tracks(pid)
    if len(rows) >= MAX_PLAYLIST_TRACKS:
        return 'full'
    key = _norm(f"{performer} {title}")
    if any(_norm(f"{r[3]} {r[2]}") == key for r in rows):
        return 'dup'
    db("INSERT INTO playlist_tracks (playlist_id, file_id, title, performer, added_by, ts) VALUES (?, ?, ?, ?, ?, ?)",
       (pid, file_id, title, performer, added_by, now_str()))
    return 'ok'
