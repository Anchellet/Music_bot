"""База данных SQLite: пользователи, история, избранное, кэш, плейлисты, язык."""
import datetime
import os
import re
import sqlite3
import tempfile

from config import BOT_USERNAME, DB_FILE, MAX_PLAYLISTS, MAX_PLAYLIST_TRACKS
from helpers import _norm, now_str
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


def db(sql, params=(), fetch=None):
    conn = sqlite3.connect(DB_FILE, timeout=10)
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
    finally:
        conn.close()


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


def add_user(user_id, username, lang_code=None):
    date = datetime.datetime.now().strftime("%Y-%m-%d")
    db("INSERT INTO users (user_id, username, join_date) VALUES (?, ?, ?) "
       "ON CONFLICT(user_id) DO UPDATE SET username = excluded.username", (user_id, username, date))
    if lang_code is not None:
        ensure_lang(user_id, lang_code)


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
    db("DELETE FROM search_log WHERE user_id = ? AND id NOT IN "
       "(SELECT id FROM search_log WHERE user_id = ? ORDER BY id DESC LIMIT 100)", (user_id, user_id))


def get_stats(user_id):
    return db("SELECT COUNT(*) FROM history WHERE user_id = ?", (user_id,), "one")[0]


def get_history(user_id):
    rows = db("SELECT query FROM history WHERE user_id = ? ORDER BY id DESC LIMIT 10", (user_id,), "all")
    return [row[0] for row in rows]


def add_to_favorites(user_id, query):
    exists = db("SELECT 1 FROM favorites WHERE user_id = ? AND query = ?", (user_id, query), "one")
    if exists:
        return False
    db("INSERT INTO favorites (user_id, query) VALUES (?, ?)", (user_id, query))
    return True


def get_favorites(user_id):
    rows = db("SELECT query FROM favorites WHERE user_id = ? ORDER BY id DESC LIMIT 30", (user_id,), "all")
    return [row[0] for row in rows]


def clear_favorites(user_id):
    db("DELETE FROM favorites WHERE user_id = ?", (user_id,))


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
    conn = sqlite3.connect(DB_FILE, timeout=10)
    try:
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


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
