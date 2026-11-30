import os
import re
import time
import shutil
import tempfile
import itertools
import threading
import subprocess
import sqlite3
import datetime
from collections import OrderedDict, deque
from concurrent.futures import ThreadPoolExecutor
from html import escape
from io import BytesIO
from urllib.parse import urlparse

import requests
import telebot
import yt_dlp
from PIL import Image, ImageOps
from telebot import types

# =====================================================================
#  НАСТРОЙКИ (секреты берутся ТОЛЬКО из переменных окружения)
# =====================================================================
BOT_TOKEN = os.environ["BOT_TOKEN"]
AUDD_API_TOKEN = os.environ.get("AUDD_API_TOKEN")          # нужен только для Shazam
BOT_USERNAME = os.environ.get("BOT_USERNAME", "@anchelletmusic_bot")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "1684026167"))
DATA_DIR = os.environ.get("DATA_DIR", ".")                 # папка для базы и логов (/data на Blitz)
os.makedirs(DATA_DIR, exist_ok=True)

DB_FILE = os.path.join(DATA_DIR, "music_bot.db")
LOG_FILE = os.path.join(DATA_DIR, "bot_logs.txt")
DOWNLOADS = "downloads"

VERSION = "1.2"
MAX_FILE_SIZE_MB = 49            # лимит Telegram для ботов - 50 МБ
MAX_DURATION_SEC = 15 * 60       # дольше 15 минут не качаем
MAX_PARALLEL_DOWNLOADS = 3       # одновременных загрузок (бережём память и процессор)
MAX_TRACKS_IN_MEMORY = 300
SEARCH_TTL_SEC = 600             # кэш результатов поиска
WAIT_TTL_SEC = 300               # сколько ждём новое название/автора/обложку
FLOOD_GAP_SEC = 1.5              # пауза между запросами одного человека
LOG_MAX_BYTES = 5 * 1024 * 1024
SET_PROFILE_TEXTS = False        # НЕ менять описание бота и список команд при запуске (всё берётся из BotFather)

CAPTION = f"🎵 Скачано в {BOT_USERNAME}"
INLINE_CAPTION = f"🎵 Скачано из {BOT_USERNAME}"   # подпись под треком, отправленным через инлайн
INLINE_RESULTS = 5                                 # сколько треков показывать в инлайн-окне
# Куда бот временно загружает файл, чтобы получить file_id для инлайн-сообщения.
# По умолчанию это личка админа. Лучше свой приватный канал: добавь туда бота админом
# и укажи id канала (вида -100...) в переменной окружения STORAGE_CHAT_ID.
STORAGE_CHAT_ID = int(os.environ.get("STORAGE_CHAT_ID", str(ADMIN_ID)))

bot = telebot.TeleBot(BOT_TOKEN, threaded=True, num_threads=8)

# Состояние в памяти
user_search_cache = {}                 # user_id -> {'id', 'query', 'entries', 'ts'}
user_tracks_data = OrderedDict()       # (user_id, msg_id) -> данные трека
waiting = {}                           # user_id -> {'action', 'msg_id', 'ts'}
admin_states = {}
search_ttl_cache = {}                  # запрос -> (время, результаты)
last_action = {}                       # user_id -> время последнего запроса
busy = set()
busy_lock = threading.Lock()
search_counter = itertools.count(1)
download_slots = threading.BoundedSemaphore(MAX_PARALLEL_DOWNLOADS)
pool = ThreadPoolExecutor(max_workers=4)
yt_blocked_until = 0.0                 # YouTube временно не отдаёт треки -> идём в SoundCloud
inline_entries = OrderedDict()         # id инлайн-результата -> трек (чтобы скачать после выбора)


class UserError(Exception):
    """Ошибка с готовым текстом для пользователя."""


# =====================================================================
#  ТЕКСТЫ
# =====================================================================
MENU_SEARCH = "🎵 Поиск музыки"
MENU_SHAZAM = "🎤 Shazam (по аудио)"
MENU_EDIT = "✏️ Редактировать названия"
MENU_PROFILE = "👤 Мой профиль"
MENU_TOP = "🔥 Топ запросов"
MENU_HELP = "❓ Помощь"
MENU_BUTTONS = (MENU_SEARCH, MENU_SHAZAM, MENU_EDIT, MENU_PROFILE, MENU_TOP, MENU_HELP)

HELP_TEXT = (
    "💡 <b>Как мной пользоваться</b>\n\n"
    "🔎 <b>Поиск.</b> Напиши название трека или «автор + название».\n"
    "🔗 <b>Ссылка.</b> Пришли ссылку на YouTube или SoundCloud, и я скачаю трек.\n"
    "🎤 <b>Shazam.</b> Отправь голосовое или аудио с играющей музыкой, и я узнаю, что это.\n"
    "✏️ <b>Редактор.</b> Нажми «Редактировать названия» в меню и пришли mp3: я поменяю название, автора или обложку. "
    "Те же кнопки есть под каждым скачанным треком.\n"
    "📜 <b>Текст песни.</b> Кнопка под треком.\n"
    f"⚡ <b>Инлайн.</b> В любом чате набери {BOT_USERNAME} и название песни.\n\n"
    "✖️ /cancel отменяет текущее действие."
)

MSG_NOT_FOUND = "😕 <b>Ничего не нашёл.</b>\nПопробуй изменить запрос или написать «автор + название»."
MSG_SEARCH_ERROR = "⚠️ <b>Поиск сейчас не отвечает.</b>\nПопробуй ещё раз через минуту."
MSG_EXPIRED_SEARCH = "⌛ Список устарел. Отправь запрос ещё раз."
MSG_EXPIRED_TRACK = "⌛ Данные трека устарели. Скачай его заново."
MSG_BUSY = "⏳ Я ещё скачиваю твой предыдущий трек. Дождись его."
MSG_FLOOD = "🐢 Не так быстро! Подожди пару секунд."
MSG_DL_FAILED = ("😔 <b>Не получилось скачать этот трек.</b>\n"
                 "Выбери другой вариант из списка или попробуй чуть позже.")
MSG_TOO_LONG = f"⏱ Трек длиннее {MAX_DURATION_SEC // 60} минут. Такие я не качаю."


def h(value):
    return escape(str(value if value is not None else ""), quote=False)


# =====================================================================
#  БАЗА ДАННЫХ
# =====================================================================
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


def now_str():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def add_user(user_id, username):
    date = datetime.datetime.now().strftime("%Y-%m-%d")
    db("INSERT INTO users (user_id, username, join_date) VALUES (?, ?, ?) "
       "ON CONFLICT(user_id) DO UPDATE SET username = excluded.username", (user_id, username, date))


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


# =====================================================================
#  ЛОГИ
# =====================================================================
def write_log(username, user_id, search_type, query, selected=""):
    try:
        uname = f"@{username}" if username else f"User_{user_id}"
        line = f"[{now_str()}] {uname} - {user_id} - {search_type} - Искал: {query} - Выбрал: {selected}"
        print(line, flush=True)  # видно во вкладке «Журналы» на Blitz
        if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > LOG_MAX_BYTES:
            os.replace(LOG_FILE, LOG_FILE + ".old")
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception as e:
        print(f"Ошибка логирования: {e}")


def tail_log(count=15):
    if not os.path.exists(LOG_FILE):
        return []
    with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as f:
        return [line.rstrip("\n") for line in deque(f, maxlen=count)]


# =====================================================================
#  ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# =====================================================================
def clear_old_files():
    shutil.rmtree(DOWNLOADS, ignore_errors=True)
    os.makedirs(DOWNLOADS, exist_ok=True)


def make_temp_dir():
    os.makedirs(DOWNLOADS, exist_ok=True)
    return tempfile.mkdtemp(dir=DOWNLOADS)


def format_duration(seconds):
    if not seconds:
        return "—"
    minutes, secs = divmod(int(seconds), 60)
    return f"{minutes}:{secs:02d}"


def short(text, limit=70):
    text = str(text or "")
    return text if len(text) <= limit else text[:limit - 1] + "…"


def progress_bar(percent, width=10):
    filled = max(0, min(width, int(percent / 100 * width)))
    return "▰" * filled + "▱" * (width - filled)


def make_thumb(image_bytes, path):
    img = Image.open(BytesIO(image_bytes)).convert("RGB")
    img = ImageOps.fit(img, (320, 320))  # квадратная обложка по центру
    img.save(path, "JPEG", quality=85)


def fetch_bytes(url, timeout=6):
    if not url:
        return None
    try:
        r = requests.get(url, timeout=timeout)
        if r.status_code == 200 and r.content:
            return r.content
    except Exception:
        pass
    return None


GARBAGE_WORDS = [
    'official music video', 'official video', 'official audio', 'lyric video', 'lyrics video',
    'music video', 'visualizer', 'remastered', 'премьера клипа', 'премьера', 'клип', 'lyrics',
    'audio', 'video', '4k', 'hd', 'hq', 'mv',
]


def clean_metadata(title, uploader):
    title = title or "Unknown"
    uploader = uploader or "Unknown"
    clean_title = re.sub(r'[\(\[].*?[\)\]]', '', title)
    for word in GARBAGE_WORDS:
        clean_title = re.sub(rf'\b{re.escape(word)}\b', '', clean_title, flags=re.IGNORECASE)
    clean_title = re.sub(r'\s{2,}', ' ', clean_title).strip(" -–—_|")

    parts = re.split(r'\s[-–—]\s', clean_title, maxsplit=1)
    if len(parts) == 2 and parts[0].strip() and parts[1].strip():
        artist, track_name = parts[0].strip(), parts[1].strip()
    else:
        artist = uploader.replace(' - Topic', '').strip()
        track_name = clean_title
    return (track_name or title)[:120], (artist or uploader)[:120]


def trim_audio(path, seconds=25):
    """Для Shazam хватает коротких 25 секунд: так распознавание быстрее."""
    out = path + ".short.mp3"
    try:
        subprocess.run(["ffmpeg", "-y", "-i", path, "-t", str(seconds), "-vn", "-acodec", "libmp3lame",
                        "-b:a", "96k", out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=20, check=True)
        if os.path.exists(out) and os.path.getsize(out) > 0:
            return out
    except Exception as e:
        print(f"[TRIM] {e}")
    return path


def too_fast(user_id):
    now = time.time()
    previous = last_action.get(user_id, 0)
    last_action[user_id] = now
    return now - previous < FLOOD_GAP_SEC


def safe_edit(text, chat_id, message_id, markup=None):
    try:
        return bot.edit_message_text(text, chat_id, message_id, parse_mode='HTML', reply_markup=markup)
    except Exception as e:
        if "not modified" not in str(e):
            print(f"[EDIT] {e}")
        return None


# =====================================================================
#  ТЕКСТЫ ПРОФИЛЯ И КЛАВИАТУРЫ
# =====================================================================
def get_main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(types.KeyboardButton(MENU_SEARCH), types.KeyboardButton(MENU_SHAZAM))
    markup.add(types.KeyboardButton(MENU_EDIT))
    markup.add(types.KeyboardButton(MENU_PROFILE), types.KeyboardButton(MENU_TOP))
    markup.add(types.KeyboardButton(MENU_HELP))
    return markup


def get_track_edit_menu(user_id, msg_id):
    markup = types.InlineKeyboardMarkup(row_width=3)
    markup.add(
        types.InlineKeyboardButton("✏️ Название", callback_data=f"ed_title_{user_id}_{msg_id}"),
        types.InlineKeyboardButton("👤 Автор", callback_data=f"ed_artist_{user_id}_{msg_id}"),
        types.InlineKeyboardButton("🖼 Обложка", callback_data=f"ed_cover_{user_id}_{msg_id}"),
    )
    markup.add(
        types.InlineKeyboardButton("📜 Текст песни", callback_data=f"lyrics_{user_id}_{msg_id}"),
        types.InlineKeyboardButton("❤️ В избранное", callback_data=f"fav_track_{user_id}_{msg_id}"),
    )
    markup.add(types.InlineKeyboardButton("⬅️ Назад к поиску", callback_data=f"back_search_{user_id}"))
    return markup


NUMBER_EMOJI = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣"]


def generate_search_message(user_id):
    search = user_search_cache.get(user_id)
    if not search:
        return None, None
    markup = types.InlineKeyboardMarkup(row_width=5)
    text = f"🎧 <b>Вот что нашлось</b> по запросу «{h(short(search['query'], 50))}»\n\n"
    buttons = []
    for i, entry in enumerate(search['entries']):
        text += (f"{NUMBER_EMOJI[i]} <b>{h(short(entry['title']))}</b>\n"
                 f"      👤 {h(short(entry['uploader'], 40))} · ⏱ {format_duration(entry['duration'])}\n\n")
        buttons.append(types.InlineKeyboardButton(f"⬇️ {i + 1}", callback_data=f"dl_{search['id']}_{i}_{user_id}"))
    text += "👇 Нажми на номер, чтобы скачать"
    markup.row(*buttons)
    markup.add(types.InlineKeyboardButton("✖️ Закрыть", callback_data="back_to_menu"))
    return text, markup


def profile_view(user_id):
    text = ("👤 <b>Твой профиль</b>\n\n"
            f"🆔 ID: <code>{user_id}</code>\n"
            f"📅 С нами с: <b>{h(get_join_date(user_id))}</b>\n"
            f"🎵 Скачано треков: <b>{get_stats(user_id)}</b>\n"
            f"❤️ В избранном: <b>{len(get_favorites(user_id))}</b>")
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(types.InlineKeyboardButton("📜 История", callback_data="history"),
               types.InlineKeyboardButton("❤️ Избранное", callback_data="show_favorites"))
    return text, markup


def back_to_profile_markup(extra=None):
    markup = types.InlineKeyboardMarkup(row_width=2)
    row = ([extra] if extra else []) + [types.InlineKeyboardButton("⬅️ Назад", callback_data="profile_back")]
    markup.add(*row)
    return markup


def admin_text():
    users, tracks, new_today, tracks_today = get_total_stats()
    return ("👑 <b>Админ-панель</b>\n\n"
            f"👥 Пользователей: <b>{users}</b> (сегодня +{new_today})\n"
            f"🎵 Скачано треков: <b>{tracks}</b> (сегодня {tracks_today})")


def admin_markup():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("📢 Рассылка", callback_data="admin_broadcast"),
        types.InlineKeyboardButton("📊 Обновить", callback_data="admin_stats"),
        types.InlineKeyboardButton("📋 Последние действия", callback_data="admin_logs"),
        types.InlineKeyboardButton("💾 База данных", callback_data="admin_backup"),
        types.InlineKeyboardButton("📄 Файл логов", callback_data="admin_logfile"),
        types.InlineKeyboardButton("🔗 Рекламные ссылки", callback_data="admin_links"),
    )
    return markup


# =====================================================================
#  ТЕКСТЫ ПЕСЕН
# =====================================================================
CYR_RE = re.compile(r'[а-яёіїєґ]', re.IGNORECASE)
LRC_TIME_RE = re.compile(r'\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]')
LYRICS_HEADERS = {'User-Agent': 'MusicTelegramBot/1.0'}   # только латиница: HTTP-заголовки не принимают кириллицу
LYRICS_MIN_SCORE = 0.65          # ниже этого считаем, что нашлась другая песня
LYRICS_BUDGET_SEC = 25           # общий лимит времени на поиск текста


def _norm(text):
    """Нормализация для сравнения: без регистра, скобок, feat., знаков и «ё»."""
    text = (text or '').lower().replace('ё', 'е')
    text = re.sub(r'[\(\[].*?[\)\]]', ' ', text)
    text = re.sub(r'\b(?:feat|ft|при участии)\b.*$', ' ', text)
    text = re.sub(r'\b(?:topic|vevo|official)\b', ' ', text)
    text = re.sub(r'[^\w\s]|_', ' ', text)
    return ' '.join(text.split())


def _clean_for_lyrics(text):
    """Строка для запроса: без скобок, feat. и мусора вроде « - Topic»."""
    text = re.sub(r'[\(\[].*?[\)\]]', ' ', text or '')
    text = re.sub(r'\s+(?:feat|ft)\.?\s.*$', ' ', text, flags=re.IGNORECASE)
    text = re.sub(r'\s*-\s*Topic\b|\bVEVO\b', ' ', text, flags=re.IGNORECASE)
    return ' '.join(text.split())


def _cyr_share(text):
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for c in letters if CYR_RE.match(c)) / len(letters)


def _match_score(item_artist, item_title, artist, title):
    """0..1: насколько найденная песня совпадает с нужной (название важнее автора)."""
    want_t, got_t = set(_norm(title).split()), set(_norm(item_title).split())
    want_a, got_a = set(_norm(artist).split()), set(_norm(item_artist).split())
    if not want_t or not got_t:
        return 0.0
    title_score = len(want_t & got_t) / len(want_t | got_t)
    artist_score = len(want_a & got_a) / len(want_a) if want_a else 0.5
    if want_a and artist_score == 0 and len(want_t) < 2:
        return 0.0   # короткое название и другой автор: почти наверняка чужая песня
    return title_score * 0.65 + artist_score * 0.35


def _item_text(item):
    text = (item.get('plainLyrics') or '').strip()
    if not text and item.get('syncedLyrics'):
        text = LRC_TIME_RE.sub('', item['syncedLyrics'])
        text = '\n'.join(line.strip() for line in text.splitlines()).strip()
    return text


def _lyrics_lrclib(artist, title):
    """LRCLIB: несколько запросов, выбор лучшего совпадения, у русских песен приоритет русскому тексту."""
    want_cyr = bool(CYR_RE.search(f"{artist} {title}"))
    queries = [
        {'track_name': title, 'artist_name': artist},
        {'q': f"{artist} {title}"},
        {'q': title},
    ]
    started = time.time()
    best, best_score = None, 0.0
    errors = 0
    seen = set()
    for params in queries:
        if time.time() - started > LYRICS_BUDGET_SEC / 2:
            break
        try:
            r = requests.get("https://lrclib.net/api/search", params=params, headers=LYRICS_HEADERS, timeout=8)
            r.raise_for_status()
            items = r.json() or []
        except Exception as e:
            errors += 1
            print(f"[ТЕКСТ lrclib] {params}: {e}")
            continue
        for item in items:
            if item.get('id') in seen or item.get('instrumental'):
                continue
            seen.add(item.get('id'))
            text = _item_text(item)
            if not text:
                continue
            score = _match_score(item.get('artistName'), item.get('trackName') or item.get('name'), artist, title)
            if want_cyr:
                share = _cyr_share(text)
                score += 0.15 if share > 0.5 else (-0.1 if share < 0.1 else 0)   # русский текст в приоритете
            if score > best_score:
                best, best_score = text, score
        if best_score >= 1.0:
            break
    if best and best_score >= LYRICS_MIN_SCORE:
        return best
    if errors == len(queries):
        raise RuntimeError("lrclib не отвечает")
    return None


def _lyrics_ovh(artist, title):
    """Запасной источник: lyrics.ovh (по-русски покрывает хуже, поэтому он второй)."""
    r = requests.get("https://api.lyrics.ovh/v1/" + requests.utils.quote(artist.strip(), safe='') + "/" +
                     requests.utils.quote(title.strip(), safe=''), headers=LYRICS_HEADERS, timeout=8)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return (r.json().get('lyrics') or '').strip() or None


def _trim_lyrics(text, limit=3000):
    if len(text) <= limit:
        return text
    cut = text[:limit]
    if '\n' in cut:
        cut = cut[:cut.rfind('\n')]
    return cut + "…\n\n(текст обрезан)"


def get_lyrics(artist, title):
    """Возвращает (текст, None) или (None, сообщение об ошибке)."""
    clean_artist, clean_title = _clean_for_lyrics(artist), _clean_for_lyrics(title)
    first_artist = re.split(r',|&|\sи\s|\sx\s|\sfeat\.?\s|\sft\.?\s', clean_artist, flags=re.IGNORECASE)[0].strip()
    variants = [(clean_artist, clean_title)]
    if first_artist and first_artist != clean_artist:
        variants.append((first_artist, clean_title))   # у дуэтов ищем ещё и по первому автору

    answered = False
    started = time.time()
    for source in (_lyrics_lrclib, _lyrics_ovh):
        for art, name in variants:
            if time.time() - started > LYRICS_BUDGET_SEC:
                break
            try:
                text = source(art, name)
                answered = True
                if text:
                    return _trim_lyrics(text), None
            except Exception as e:
                print(f"[ОШИБКА ТЕКСТА] {source.__name__}: {e}")
    if answered:
        return None, "🤷 Текст для этой песни не найден. Попробуй поправить название или автора."
    return None, "⚠️ Сервисы текстов сейчас не отвечают. Попробуй позже."


# =====================================================================
#  ПОИСК
# =====================================================================
def ydl_base():
    opts = {'quiet': True, 'no_warnings': True, 'noplaylist': True, 'socket_timeout': 20}
    if os.path.exists('cookies.txt'):  # необязательно: куки YouTube
        opts['cookiefile'] = 'cookies.txt'
    return opts


def yt_is_blocked():
    return time.time() < yt_blocked_until


def mark_yt_blocked(error):
    """YouTube просит войти / ограничил IP хостинга: 10 минут работаем через SoundCloud."""
    global yt_blocked_until
    text = str(error)
    if "Sign in" in text or "confirm you" in text or "HTTP Error 429" in text:
        yt_blocked_until = time.time() + 600


YT_THUMB = "https://i.ytimg.com/vi/{}/hqdefault.jpg"


def normalize_entry(raw, source):
    video_id = raw.get('id')
    if not video_id:
        return None
    if raw.get('is_live') or raw.get('live_status') in ('is_live', 'is_upcoming'):
        return None
    url = raw.get('url') or raw.get('webpage_url') or ''
    if source == 'yt' and not url.startswith('http'):
        url = f"https://www.youtube.com/watch?v={video_id}"
    if not url.startswith('http'):
        return None
    if source == 'yt':
        thumb = YT_THUMB.format(video_id)
    else:
        thumbs = raw.get('thumbnails') or []
        thumb = raw.get('thumbnail') or (thumbs[-1].get('url') if thumbs else None)
    return {
        'key': f"{source}:{video_id}",
        'source': source,
        'url': url,
        'title': raw.get('title') or 'Unknown',
        'uploader': raw.get('uploader') or raw.get('channel') or 'Unknown',
        'duration': raw.get('duration'),
        'thumb': thumb,
    }


def flat_search(source, query):
    prefix = 'ytsearch6' if source == 'yt' else 'scsearch6'
    opts = {**ydl_base(), 'extract_flat': True, 'socket_timeout': 12}
    with yt_dlp.YoutubeDL(opts) as ydl:
        result = ydl.extract_info(f"{prefix}:{query}", download=False)
    entries = []
    for raw in (result or {}).get('entries') or []:
        entry = normalize_entry(raw, source) if raw else None
        if entry and (not entry['duration'] or entry['duration'] <= MAX_DURATION_SEC):
            entries.append(entry)
    return entries[:5]


def search_tracks(query):
    key = query.lower()
    cached = search_ttl_cache.get(key)
    if cached and time.time() - cached[0] < SEARCH_TTL_SEC:
        return cached[1]
    order = ('sc', 'yt') if yt_is_blocked() else ('yt', 'sc')
    entries = []
    for source in order:
        try:
            entries = flat_search(source, query)
        except Exception as e:
            print(f"[ПОИСК {source}] {e}")
        if entries:
            break
    if entries:
        if len(search_ttl_cache) > 200:
            search_ttl_cache.clear()
        search_ttl_cache[key] = (time.time(), entries)
    return entries


def search_music(message, query, search_type="Текст", status_msg=None):
    chat_id = message.chat.id
    user = message.from_user
    bot.send_chat_action(chat_id, 'typing')
    text = f"🔎 Ищу <b>{h(short(query, 120))}</b>…"
    if status_msg:
        safe_edit(text, chat_id, status_msg.message_id)
        msg = status_msg
    else:
        msg = bot.reply_to(message, text, parse_mode='HTML')
    write_log(user.username, user.id, search_type, query)

    try:
        entries = search_tracks(query.replace('-', ' ').strip())
    except Exception as e:
        print(f"[ОШИБКА ПОИСКА] {e}")
        safe_edit(MSG_SEARCH_ERROR, chat_id, msg.message_id)
        return
    if not entries:
        safe_edit(MSG_NOT_FOUND, chat_id, msg.message_id)
        return

    user_search_cache[user.id] = {'id': next(search_counter), 'query': query, 'entries': entries, 'ts': time.time()}
    text, markup = generate_search_message(user.id)
    safe_edit(text, chat_id, msg.message_id, markup)


# =====================================================================
#  ОТПРАВКА И РЕГИСТРАЦИЯ ТРЕКОВ
# =====================================================================
def audio_thumb_id(audio):
    thumb = getattr(audio, 'thumbnail', None) or getattr(audio, 'thumb', None)
    return thumb.file_id if thumb else None


def send_audio_safe(chat_id, audio, title, performer, thumb_path=None, duration=None):
    """Работает и со старыми (thumb), и с новыми (thumbnail) версиями pyTelegramBotAPI."""
    kwargs = {'title': title, 'performer': performer, 'caption': CAPTION, 'timeout': 120}
    if duration:
        kwargs['duration'] = int(duration)
    thumb_file = open(thumb_path, 'rb') if thumb_path and os.path.exists(thumb_path) else None
    try:
        if thumb_file:
            try:
                return bot.send_audio(chat_id, audio, thumbnail=thumb_file, **kwargs)
            except TypeError:
                if hasattr(audio, 'seek'):
                    audio.seek(0)
                thumb_file.seek(0)
                return bot.send_audio(chat_id, audio, thumb=thumb_file, **kwargs)
        return bot.send_audio(chat_id, audio, **kwargs)
    finally:
        if thumb_file:
            thumb_file.close()


def remember_track(user_id, msg_id, data):
    user_tracks_data[(user_id, msg_id)] = data
    while len(user_tracks_data) > MAX_TRACKS_IN_MEMORY:
        user_tracks_data.popitem(last=False)
    save_user_track(user_id, msg_id, data)


def forget_track(user_id, msg_id):
    user_tracks_data.pop((user_id, msg_id), None)
    delete_user_track(user_id, msg_id)


def get_track(user_id, msg_id):
    data = user_tracks_data.get((user_id, msg_id))
    if data:
        return data
    data = load_user_track(user_id, msg_id)  # после перезапуска берём из базы
    if data:
        user_tracks_data[(user_id, msg_id)] = data
    return data


def register_track(chat_id, user_id, sent, title, performer):
    """Запоминает трек и вешает под него кнопки."""
    data = {'file_id': sent.audio.file_id, 'thumb_id': audio_thumb_id(sent.audio),
            'title': title, 'performer': performer, 'msg_id': sent.message_id}
    remember_track(user_id, sent.message_id, data)
    try:
        bot.edit_message_reply_markup(chat_id, sent.message_id,
                                      reply_markup=get_track_edit_menu(user_id, sent.message_id))
    except Exception as e:
        print(f"[КНОПКИ] {e}")
    return data


def apply_track_edit(chat_id, user_id, msg_id, title=None, performer=None, cover_bytes=None):
    """Telegram не меняет теги при отправке по file_id, поэтому файл загружается заново."""
    data = get_track(user_id, msg_id)
    if not data:
        raise UserError(MSG_EXPIRED_TRACK)
    new_title = (title if title is not None else data['title'])[:120]
    new_performer = (performer if performer is not None else data['performer'])[:120]

    work_dir = make_temp_dir()
    try:
        audio_bytes = bot.download_file(bot.get_file(data['file_id']).file_path)
        thumb_path = os.path.join(work_dir, 'thumb.jpg')
        if cover_bytes:
            make_thumb(cover_bytes, thumb_path)
        elif data.get('thumb_id'):
            make_thumb(bot.download_file(bot.get_file(data['thumb_id']).file_path), thumb_path)
        audio = BytesIO(audio_bytes)
        audio.name = 'track.mp3'
        sent = send_audio_safe(chat_id, audio, new_title, new_performer, thumb_path)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

    forget_track(user_id, msg_id)
    try:
        bot.delete_message(chat_id, msg_id)
    except Exception:
        pass
    register_track(chat_id, user_id, sent, new_title, new_performer)
    save_inline_cache(f"{new_performer} {new_title}", sent.audio.file_id, new_title, new_performer)


# =====================================================================
#  СКАЧИВАНИЕ
# =====================================================================
def make_progress_hook(chat_id, message_id, header, inline_id=None):
    state = {'last': 0.0, 'stage': 'download'}
    interval = 3.5 if inline_id else 2.5

    def push(text):
        if inline_id:
            safe_edit_inline(text, inline_id, inline_loading_markup())
        else:
            safe_edit(text, chat_id, message_id)

    def hook(d):
        try:
            if d.get('status') == 'downloading':
                now = time.time()
                if now - state['last'] < interval:
                    return
                total = d.get('total_bytes') or d.get('total_bytes_estimate')
                if not total:
                    return
                state['last'] = now
                percent = int(d.get('downloaded_bytes', 0) * 100 / total)
                push(f"⬇️ <b>Скачиваю…</b>\n{header}\n\n{progress_bar(percent)} {percent}%")
            elif d.get('status') == 'finished' and state['stage'] == 'download':
                state['stage'] = 'convert'
                push(f"🎛 <b>Обрабатываю звук…</b>\n{header}\n\n{progress_bar(100)} 100%")
        except Exception:
            pass

    return hook


def download_audio(entry, work_dir, performer, title, hook):
    """Пробует источники по очереди: прямая ссылка, затем поиск того же трека в SoundCloud."""
    outtmpl = os.path.join(work_dir, 'audio.%(ext)s')
    mp3_path = os.path.join(work_dir, 'audio.mp3')
    expected = entry.get('duration')
    base_opts = {
        **ydl_base(),
        'format': 'bestaudio[abr<=160]/bestaudio/best',   # лёгкий аудиопоток: меньше качать
        'postprocessors': [{'key': 'FFmpegExtractAudio', 'preferredcodec': 'mp3', 'preferredquality': '128'}],
        'outtmpl': outtmpl,
        'noprogress': True,
        'progress_hooks': [hook],
        'concurrent_fragment_downloads': 4,
        'http_chunk_size': 10 * 1024 * 1024,
        'retries': 3,
        'fragment_retries': 3,
        'max_filesize': 80 * 1024 * 1024,
        'match_filter': yt_dlp.utils.match_filter_func(f"duration <=? {MAX_DURATION_SEC}"),
    }

    targets = []
    if entry['source'] == 'yt':
        if not yt_is_blocked():
            targets.append(('yt', entry['url']))
    else:
        targets.append(('sc', entry['url']))
    targets.append(('sc', f"scsearch1:{performer} {title}"))

    last_error = None
    for source, target in targets:
        try:
            opts = dict(base_opts)
            if source == 'sc':
                opts.pop('cookiefile', None)
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(target, download=True)
            if info and info.get('entries'):
                info = next((item for item in info['entries'] if item), None)
            if not info or not os.path.exists(mp3_path):
                raise RuntimeError("источник ничего не отдал")
            duration = info.get('duration')
            if expected and duration and duration < expected * 0.5:
                os.remove(mp3_path)
                raise RuntimeError("получен только фрагмент трека")
            return info, mp3_path
        except Exception as e:
            last_error = e
            print(f"[ИСТОЧНИК {source}] {e}")
            if source == 'yt':
                mark_yt_blocked(e)
    raise last_error or RuntimeError("не удалось скачать")


def run_download(chat_id, user, status_id, entry):
    user_id = user.id
    with busy_lock:
        if user_id in busy:
            bot.send_message(chat_id, MSG_BUSY)
            return
        busy.add(user_id)

    work_dir = None
    got_slot = False
    try:
        if entry.get('duration') and entry['duration'] > MAX_DURATION_SEC:
            safe_edit(MSG_TOO_LONG, chat_id, status_id)
            return

        title, performer = clean_metadata(entry['title'], entry['uploader'])
        header = f"🎵 <b>{h(performer)} — {h(title)}</b>"

        # 1) Уже скачивали этот трек: отправляем по file_id мгновенно
        cached = get_cached_track(entry['key'])
        if cached:
            safe_edit(f"⚡ <b>Нашёл в кэше!</b>\n{header}\n\n📤 Отправляю…", chat_id, status_id)
            try:
                sent = bot.send_audio(chat_id, cached[0], caption=CAPTION, timeout=60)
                finish_download(chat_id, user, status_id, sent, title, performer, entry, cached_hit=True)
                return
            except Exception as e:
                print(f"[КЭШ] не вышло, качаю заново: {e}")

        # 2) Ограничиваем число одновременных загрузок
        if not download_slots.acquire(blocking=False):
            safe_edit(f"⏳ <b>Ты в очереди</b>\n{header}\n\nСкоро начну…", chat_id, status_id)
            download_slots.acquire()
        got_slot = True

        safe_edit(f"⬇️ <b>Скачиваю…</b>\n{header}\n\n{progress_bar(0)} 0%", chat_id, status_id)
        bot.send_chat_action(chat_id, 'upload_voice')
        work_dir = make_temp_dir()
        thumb_future = pool.submit(fetch_bytes, entry.get('thumb'))  # обложка грузится параллельно

        hook = make_progress_hook(chat_id, status_id, header)
        info, mp3_file = download_audio(entry, work_dir, performer, title, hook)

        size_mb = os.path.getsize(mp3_file) / (1024 * 1024)
        if size_mb > MAX_FILE_SIZE_MB:
            safe_edit(f"📦 Файл получился слишком большим ({size_mb:.0f} МБ). Выбери другой вариант.",
                      chat_id, status_id)
            return

        safe_edit(f"📤 <b>Отправляю…</b>\n{header}", chat_id, status_id)
        thumb_path = None
        try:
            thumb_bytes = thumb_future.result(timeout=8) or fetch_bytes(info.get('thumbnail'))
            if thumb_bytes:
                thumb_path = os.path.join(work_dir, 'thumb.jpg')
                make_thumb(thumb_bytes, thumb_path)
        except Exception as e:
            print(f"[ОБЛОЖКА] {e}")
            thumb_path = None

        duration = info.get('duration') or entry.get('duration')
        with open(mp3_file, 'rb') as audio:
            sent = send_audio_safe(chat_id, audio, title, performer, thumb_path, duration)
        finish_download(chat_id, user, status_id, sent, title, performer, entry, cached_hit=False)

    except UserError as e:
        safe_edit(str(e), chat_id, status_id)
    except Exception as e:
        print(f"[ОШИБКА СКАЧИВАНИЯ] {e}")
        safe_edit(MSG_DL_FAILED, chat_id, status_id)
    finally:
        if got_slot:
            download_slots.release()
        with busy_lock:
            busy.discard(user_id)
        if work_dir:
            shutil.rmtree(work_dir, ignore_errors=True)


def finish_download(chat_id, user, status_id, sent, title, performer, entry, cached_hit):
    register_track(chat_id, user.id, sent, title, performer)
    save_to_history(user.id, f"{performer} - {title}")
    if not cached_hit:
        save_cached_track(entry['key'], sent.audio.file_id, title, performer)
    save_inline_cache(f"{performer} {title}", sent.audio.file_id, title, performer)
    write_log(user.username, user.id, "Выбор трека", f"{performer} - {title}",
              "из кэша" if cached_hit else "Успешно скачан")
    try:
        bot.delete_message(chat_id, status_id)
    except Exception:
        pass


# =====================================================================
#  ИНЛАЙН-ЗАГРУЗКА (трек отправляется в любой чат)
# =====================================================================
def remember_inline_entry(entry):
    inline_entries[entry['key']] = entry
    inline_entries.move_to_end(entry['key'])
    while len(inline_entries) > 500:
        inline_entries.popitem(last=False)


def inline_loading_markup():
    # Кнопка нужна, чтобы Telegram прислал боту inline_message_id и бот смог заменить сообщение треком
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("⏳ Загрузка…", callback_data="inline_wait"))
    return markup


def safe_edit_inline(text, inline_id, markup=None):
    try:
        return bot.edit_message_text(text, inline_message_id=inline_id, parse_mode='HTML', reply_markup=markup)
    except Exception as e:
        if "not modified" not in str(e):
            print(f"[EDIT INLINE] {e}")
        return None


def inline_send_audio(inline_id, file_id, title, performer):
    """Заменяет сообщение «Загрузка…» самим треком. reply_markup не передаём, поэтому кнопка исчезает."""
    media = types.InputMediaAudio(file_id, caption=INLINE_CAPTION, title=title, performer=performer)
    bot.edit_message_media(media, inline_message_id=inline_id)


def inline_finish(user, entry, file_id, title, performer, cached_hit):
    save_to_history(user.id, f"{performer} - {title}")
    if not cached_hit:
        save_cached_track(entry['key'], file_id, title, performer)
    save_inline_cache(f"{performer} {title}", file_id, title, performer)
    write_log(user.username, user.id, "Инлайн", f"{performer} - {title}",
              "из кэша" if cached_hit else "Успешно скачан")


def run_inline_download(user, inline_id, entry):
    got_slot = False
    work_dir = None
    storage_msg = None
    title, performer = clean_metadata(entry['title'], entry['uploader'])
    header = f"🎵 <b>{h(performer)} — {h(title)}</b>"
    markup = inline_loading_markup()
    try:
        if entry.get('duration') and entry['duration'] > MAX_DURATION_SEC:
            safe_edit_inline(MSG_TOO_LONG, inline_id)
            return

        # 1) Уже скачивали: отправляем сразу
        cached = get_cached_track(entry['key'])
        if cached:
            try:
                inline_send_audio(inline_id, cached[0], title, performer)
                inline_finish(user, entry, cached[0], title, performer, cached_hit=True)
                return
            except Exception as e:
                print(f"[ИНЛАЙН КЭШ] не вышло, качаю заново: {e}")

        # 2) Очередь загрузок
        if not download_slots.acquire(blocking=False):
            safe_edit_inline(f"⏳ <b>Ты в очереди</b>\n{header}\n\nСкоро начну…", inline_id, markup)
            download_slots.acquire()
        got_slot = True

        safe_edit_inline(f"⬇️ <b>Скачиваю…</b>\n{header}\n\n{progress_bar(0)} 0%", inline_id, markup)
        work_dir = make_temp_dir()
        thumb_future = pool.submit(fetch_bytes, entry.get('thumb'))

        hook = make_progress_hook(None, None, header, inline_id=inline_id)
        info, mp3_file = download_audio(entry, work_dir, performer, title, hook)

        size_mb = os.path.getsize(mp3_file) / (1024 * 1024)
        if size_mb > MAX_FILE_SIZE_MB:
            safe_edit_inline(f"📦 Файл получился слишком большим ({size_mb:.0f} МБ). Выбери другой трек.", inline_id)
            return

        safe_edit_inline(f"📤 <b>Отправляю…</b>\n{header}", inline_id, markup)
        thumb_path = None
        try:
            thumb_bytes = thumb_future.result(timeout=8) or fetch_bytes(info.get('thumbnail'))
            if thumb_bytes:
                thumb_path = os.path.join(work_dir, 'thumb.jpg')
                make_thumb(thumb_bytes, thumb_path)
        except Exception as e:
            print(f"[ОБЛОЖКА] {e}")
            thumb_path = None

        # Инлайн-сообщение нельзя заменить загруженным файлом, только file_id.
        # Поэтому сначала загружаем трек в служебный чат и берём оттуда file_id.
        duration = info.get('duration') or entry.get('duration')
        with open(mp3_file, 'rb') as audio:
            storage_msg = send_audio_safe(STORAGE_CHAT_ID, audio, title, performer, thumb_path, duration)
        file_id = storage_msg.audio.file_id
        inline_send_audio(inline_id, file_id, title, performer)
        inline_finish(user, entry, file_id, title, performer, cached_hit=False)

    except Exception as e:
        print(f"[ОШИБКА ИНЛАЙН-ЗАГРУЗКИ] {e}")
        safe_edit_inline(MSG_DL_FAILED + f"\n\nМожно скачать в боте 👉 {BOT_USERNAME}", inline_id)
    finally:
        if got_slot:
            download_slots.release()
        if work_dir:
            shutil.rmtree(work_dir, ignore_errors=True)
        if storage_msg is not None and STORAGE_CHAT_ID == ADMIN_ID:
            try:
                bot.delete_message(STORAGE_CHAT_ID, storage_msg.message_id)  # не засоряем личку админа
            except Exception:
                pass


# =====================================================================
#  ССЫЛКИ
# =====================================================================
LINK_RE = re.compile(r'https?://\S+')
YT_HOSTS = ('youtube.com', 'm.youtube.com', 'music.youtube.com', 'youtu.be')
SC_HOSTS = ('soundcloud.com', 'm.soundcloud.com', 'on.soundcloud.com')


def youtube_oembed(url):
    """Название и автор без yt-dlp: работает, даже когда YouTube блокирует хостинг."""
    r = requests.get("https://www.youtube.com/oembed", params={'url': url, 'format': 'json'}, timeout=8)
    if r.ok:
        data = r.json()
        return data.get('title'), data.get('author_name')
    return None, None


def entry_from_link(url):
    host = (urlparse(url).hostname or '').lower()
    if host.startswith('www.'):
        host = host[4:]
    is_yt = host in YT_HOSTS
    is_sc = host in SC_HOSTS
    if not (is_yt or is_sc):
        raise UserError("🔗 Я принимаю ссылки только на YouTube и SoundCloud.")
    source = 'yt' if is_yt else 'sc'

    try:
        with yt_dlp.YoutubeDL({**ydl_base(), 'socket_timeout': 12}) as ydl:
            info = ydl.extract_info(url, download=False)
        if info and info.get('entries'):
            info = next((item for item in info['entries'] if item), None)
        if info:
            entry = normalize_entry({**info, 'url': info.get('webpage_url') or url}, source)
            if entry:
                return entry
            raise UserError("📡 Прямые эфиры я не скачиваю.")
    except UserError:
        raise
    except Exception as e:
        print(f"[ССЫЛКА] {e}")
        mark_yt_blocked(e)

    if is_yt:  # запасной путь: достаём название через oEmbed
        match = re.search(r'(?:v=|youtu\.be/|shorts/|embed/)([\w-]{11})', url)
        title, author = youtube_oembed(url)
        if match and title:
            return {'key': f"yt:{match.group(1)}", 'source': 'yt', 'url': url, 'title': title,
                    'uploader': author or 'Unknown', 'duration': None, 'thumb': YT_THUMB.format(match.group(1))}
    raise UserError("😕 Не смог прочитать ссылку. Проверь её или напиши название трека.")


def handle_link(message, url):
    user = message.from_user
    status = bot.reply_to(message, "🔗 <b>Читаю ссылку…</b>", parse_mode='HTML')
    write_log(user.username, user.id, "Ссылка", url)
    try:
        entry = entry_from_link(url)
    except UserError as e:
        safe_edit(str(e), message.chat.id, status.message_id)
        return
    run_download(message.chat.id, user, status.message_id, entry)


# =====================================================================
#  SHAZAM
# =====================================================================
def process_shazam(file_path, message):
    chat_id = message.chat.id
    bot.send_chat_action(chat_id, 'typing')
    msg = bot.reply_to(message, "🎧 <b>Слушаю…</b> Пытаюсь узнать, что играет.", parse_mode='HTML')
    sample = file_path
    try:
        if not AUDD_API_TOKEN:
            safe_edit("⚙️ Распознавание сейчас недоступно. Напиши название трека текстом.", chat_id, msg.message_id)
            return
        sample = trim_audio(file_path)
        with open(sample, 'rb') as f:
            response = requests.post('https://api.audd.io/', data={'api_token': AUDD_API_TOKEN},
                                     files={'file': f}, timeout=30).json()

        result = response.get('result') if response.get('status') == 'success' else None
        if result and result.get('artist') and result.get('title'):
            artist, title = result['artist'], result['title']
            safe_edit(f"✅ <b>Узнал!</b>\n🎵 {h(artist)} — {h(title)}\n\n🔎 Ищу, где скачать…", chat_id, msg.message_id)
            write_log(message.from_user.username, message.from_user.id, "Shazam", f"{artist} {title}")
            search_music(message, f"{artist} {title}", search_type="Shazam", status_msg=msg)
            return

        if response.get('status') == 'error':
            print(f"[SHAZAM] {response.get('error')}")
        safe_edit("🤔 <b>Не смог узнать трек.</b>\nПопробуй запись подольше (10–20 секунд) и без лишних шумов.",
                  chat_id, msg.message_id)
    except Exception as e:
        print(f"[ОШИБКА SHAZAM] {e}")
        safe_edit("⚠️ Не получилось распознать. Попробуй ещё раз.", chat_id, msg.message_id)
    finally:
        for path in {file_path, sample}:
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass


# =====================================================================
#  ОБРАБОТЧИКИ СООБЩЕНИЙ
# =====================================================================
def get_waiting(user_id):
    state = waiting.get(user_id)
    if state and time.time() - state['ts'] > WAIT_TTL_SEC:
        waiting.pop(user_id, None)
        return None
    return state


def send_help(chat_id):
    bot.send_message(chat_id, HELP_TEXT, parse_mode='HTML')


@bot.message_handler(commands=['start'])
def send_welcome(message):
    user = message.from_user
    existed = db("SELECT 1 FROM users WHERE user_id = ?", (user.id,), "one") is not None
    add_user(user.id, user.username)
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) > 1 and REF_CODE_RE.match(parts[1].strip()):
        try:
            record_ref(user.id, parts[1].strip(), is_new=not existed)
        except Exception as e:
            print(f"[ССЫЛКИ] {e}")
    name = h(user.first_name or "друг")
    text = (f"🎶 <b>Привет, {name}! Я музыкальный бот.</b>\n\n"
            "Вот что я умею:\n"
            "🔎 Найти и скачать трек: просто напиши название или пришли ссылку\n"
            "🎤 Узнать песню по записи: отправь голосовое или аудио\n"
            "📜 Показать текст песни\n"
            "✏️ Поменять название, автора и обложку\n"
            f"⚡ Работать в любом чате: набери {BOT_USERNAME} и название\n\n"
            f"<i>Версия {VERSION}</i>")
    bot.send_message(message.chat.id, text, parse_mode='HTML', reply_markup=get_main_menu())


@bot.message_handler(commands=['help'])
def help_command(message):
    send_help(message.chat.id)


@bot.message_handler(commands=['cancel'])
def cancel_command(message):
    waiting.pop(message.from_user.id, None)
    admin_states.pop(message.from_user.id, None)
    bot.reply_to(message, "✖️ Отменено. Можешь отправить новый запрос.")


@bot.message_handler(commands=['admin'])
def admin_panel(message):
    if message.from_user.id != ADMIN_ID:
        return
    bot.send_message(message.chat.id, admin_text(), parse_mode='HTML', reply_markup=admin_markup())


def refs_text():
    rows = ref_summary()
    if not rows:
        return ("🔗 <b>Рекламные ссылки</b>\n\nПока по ссылкам никто не заходил.\n\n"
                "Создать ссылку: <code>/link название</code>, например <code>/link tiktok</code>")
    lines = ["🔗 <b>Рекламные ссылки</b>\n"]
    for code, total, new, active in rows[:30]:
        lines.append(f"• <code>{h(code)}</code>: зашло <b>{total}</b> (новых {new or 0}, пользовались {active or 0})")
    lines.append("\nСписок людей: <code>/linkstats название</code>\nНовая ссылка: <code>/link название</code>")
    return "\n".join(lines)


@bot.message_handler(commands=['link'])
def admin_make_link(message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = (message.text or "").split(maxsplit=1)
    code = make_ref_code(parts[1]) if len(parts) > 1 else ""
    if not code:
        bot.reply_to(message, "Напиши название кампании: <code>/link tiktok</code>\n"
                              "Допустимы латиница, цифры, _ и -.", parse_mode='HTML')
        return
    bot.reply_to(message, f"🔗 Ссылка для <b>{h(code)}</b>:\n\n<code>{h(bot_link(code))}</code>\n\n"
                          f"Статистика: <code>/linkstats {h(code)}</code>",
                 parse_mode='HTML', disable_web_page_preview=True)


@bot.message_handler(commands=['links'])
def admin_links(message):
    if message.from_user.id != ADMIN_ID:
        return
    bot.send_message(message.chat.id, refs_text(), parse_mode='HTML')


@bot.message_handler(commands=['linkstats'])
def admin_link_stats(message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = (message.text or "").split(maxsplit=1)
    code = make_ref_code(parts[1]) if len(parts) > 1 else ""
    if not code:
        bot.send_message(message.chat.id, refs_text(), parse_mode='HTML')
        return
    rows = ref_users(code)
    if not rows:
        bot.reply_to(message, f"По ссылке «{code}» пока никто не заходил.\n{bot_link(code)}")
        return
    new = sum(1 for r in rows if r[3])
    active = sum(1 for r in rows if r[4])
    head = (f"🔗 <b>{h(code)}</b>\n"
            f"👥 Зашло: <b>{len(rows)}</b> (новых {new}, уже были {len(rows) - new})\n"
            f"🎵 Пользовались ботом: <b>{active}</b>\n\n")
    lines = []
    for uid, username, ts, is_new, queries in rows:
        who = f"@{h(username)}" if username else f"id {uid}"
        lines.append(f"{h(ts[5:16])} {who} {'🆕' if is_new else '↩️'} запросов: {queries}")
    body = "\n".join(lines[:40])
    if len(lines) > 40:
        body += f"\n… и ещё {len(lines) - 40} (полный список в файле)"
    bot.send_message(message.chat.id, head + body, parse_mode='HTML')
    if len(lines) > 40:
        plain = [f"{ts}\t{('@' + username) if username else 'id ' + str(uid)}\t{uid}\t"
                 f"{'новый' if is_new else 'уже был'}\tзапросов: {queries}"
                 for uid, username, ts, is_new, queries in rows]
        buf = BytesIO(("\n".join(plain)).encode('utf-8'))
        buf.name = f"link_{code}.txt"
        bot.send_document(message.chat.id, buf, caption=f"📄 Полный список: {code}")


def do_broadcast(chat_id, status_id, text):
    users = get_all_users()
    sent = failed = 0
    for index, uid in enumerate(users, 1):
        try:
            try:
                bot.send_message(uid, f"📢 <b>Сообщение от админа</b>\n\n{text}", parse_mode='HTML')
            except telebot.apihelper.ApiTelegramException as e:
                if "parse entities" not in str(e):
                    raise
                bot.send_message(uid, f"📢 Сообщение от админа\n\n{text}")
            sent += 1
        except Exception as e:
            failed += 1
            print(f"[РАССЫЛКА] {uid}: {e}")
        if index % 25 == 0:
            safe_edit(f"📤 Рассылка: {index}/{len(users)}…", chat_id, status_id)
        time.sleep(0.05)
    safe_edit(f"✅ <b>Рассылка завершена</b>\n\n📬 Доставлено: <b>{sent}</b>\n🚫 Не доставлено: <b>{failed}</b>",
              chat_id, status_id)


@bot.message_handler(commands=['song'])
def song_command(message):
    if message.from_user is None:
        return
    parts = (message.text or "").split(maxsplit=1)
    first = parts[0] if parts else ""
    if '@' in first and first.split('@', 1)[1].lower() != BOT_USERNAME.lstrip('@').lower():
        return   # команда адресована другому боту
    user = message.from_user
    add_user(user.id, user.username)
    query = parts[1].strip() if len(parts) > 1 else ""
    if not query and message.reply_to_message:      # /song в ответ на сообщение с названием
        query = (message.reply_to_message.text or message.reply_to_message.caption or "").strip()
    if not query:
        bot.reply_to(message, "🎶 Напиши название после команды:\n<code>/song Название песни</code>",
                     parse_mode='HTML')
        return
    if too_fast(user.id):
        bot.reply_to(message, MSG_FLOOD)
        return
    match = LINK_RE.search(query)
    if match:
        handle_link(message, match.group(0))
        return
    search_music(message, query[:150], search_type="Команда /song")


@bot.message_handler(content_types=['text'])
def handle_text(message):
    if message.chat.type != 'private':
        return   # в группах бот не реагирует на обычные сообщения, только на /song
    text = (message.text or "").strip()
    if not text or text.startswith('/'):
        return
    user = message.from_user
    user_id = user.id
    add_user(user_id, user.username)

    # Кнопка меню всегда отменяет незаконченные действия
    if text in MENU_BUTTONS:
        waiting.pop(user_id, None)
        admin_states.pop(user_id, None)

    if text == MENU_SEARCH:
        bot.reply_to(message, "🎶 Просто напиши название трека или «автор + название».")
        return
    if text == MENU_SHAZAM:
        bot.reply_to(message, "🎤 Отправь голосовое сообщение или аудиофайл с играющей музыкой, и я узнаю трек.")
        return
    if text == MENU_EDIT:
        waiting[user_id] = {'action': 'edit_audio', 'msg_id': 0, 'ts': time.time()}
        bot.reply_to(message,
                     "✏️ <b>Редактор названий</b>\n\n"
                     "Отправь мне аудиофайл (mp3 или m4a, до 20 МБ). Я верну его с кнопками, "
                     "где можно поменять <b>название</b>, <b>автора</b> и <b>обложку</b>.\n\n"
                     "✖️ /cancel отменяет действие.", parse_mode='HTML')
        return
    if text == MENU_PROFILE:
        profile_text, markup = profile_view(user_id)
        bot.send_message(message.chat.id, profile_text, parse_mode='HTML', reply_markup=markup)
        return
    if text == MENU_TOP:
        top = get_global_top()
        if top:
            medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"]
            lines = [f"{medals[i]} {h(short(item[0] or 'Unknown', 60))} — {item[1]}" for i, item in enumerate(top)]
            bot.send_message(message.chat.id, "🔥 <b>Популярное сейчас</b>\n\n" + "\n".join(lines), parse_mode='HTML')
        else:
            bot.send_message(message.chat.id, "📭 Пока нет данных. Скачай первый трек!")
        return
    if text == MENU_HELP:
        send_help(message.chat.id)
        return

    # Рассылка от админа
    if user_id == ADMIN_ID and admin_states.get(user_id) == 'waiting_broadcast':
        admin_states.pop(user_id, None)
        status = bot.reply_to(message, "📤 <b>Начинаю рассылку…</b>", parse_mode='HTML')
        threading.Thread(target=do_broadcast, args=(message.chat.id, status.message_id, text), daemon=True).start()
        return

    # Новое название / автор для трека
    state = get_waiting(user_id)
    if state and state['action'] in ('title', 'artist'):
        waiting.pop(user_id, None)
        status = bot.reply_to(message, "⏳ Обновляю трек…")
        try:
            if state['action'] == 'title':
                apply_track_edit(message.chat.id, user_id, state['msg_id'], title=text)
            else:
                apply_track_edit(message.chat.id, user_id, state['msg_id'], performer=text)
            bot.edit_message_text("✅ Готово! Трек обновлён.", message.chat.id, status.message_id)
            write_log(user.username, user_id, "Редактор", text, "Данные изменены")
        except UserError as e:
            safe_edit(str(e), message.chat.id, status.message_id)
        except Exception as e:
            print(f"[ОШИБКА РЕДАКТОРА] {e}")
            safe_edit("😔 Не удалось обновить трек. Файлы больше 20 МБ изменить нельзя.",
                      message.chat.id, status.message_id)
        return
    if state and state['action'] == 'edit_audio':
        bot.reply_to(message, "📎 Жду от тебя аудиофайл. Отправь трек или нажми /cancel.")
        return
    waiting.pop(user_id, None)

    if too_fast(user_id):
        bot.reply_to(message, MSG_FLOOD)
        return

    match = LINK_RE.search(text)
    if match:
        handle_link(message, match.group(0))
        return

    search_music(message, text[:150], search_type="Текст")


# =====================================================================
#  КНОПКИ
# =====================================================================
def send_lyrics(chat_id, reply_to_message, data):
    bot.send_chat_action(chat_id, 'typing')
    lyrics, error = get_lyrics(data['performer'], data['title'])
    if lyrics:
        bot.send_message(chat_id, f"📜 <b>{h(data['performer'])} — {h(data['title'])}</b>\n\n{h(lyrics)}",
                         parse_mode='HTML', reply_to_message_id=reply_to_message.message_id)
    else:
        bot.send_message(chat_id, error)


@bot.callback_query_handler(func=lambda call: True)
def callback_inline(call):
    if call.data == "inline_wait":
        try:
            bot.answer_callback_query(call.id, "⏳ Трек загружается, подожди немного")
        except Exception:
            pass
        return
    try:
        bot.answer_callback_query(call.id)
    except Exception:
        pass
    if call.message is None:  # кнопки внутри инлайн-сообщений
        return
    user_id = call.from_user.id
    chat_id = call.message.chat.id
    message_id = call.message.message_id
    data = call.data or ""

    try:
        # --- админка ---
        if data.startswith("admin_"):
            if user_id != ADMIN_ID:
                return
            if data == "admin_broadcast":
                admin_states[user_id] = 'waiting_broadcast'
                bot.send_message(chat_id, "📢 Отправь текст рассылки одним сообщением (или /cancel).")
            elif data == "admin_stats":
                safe_edit(admin_text(), chat_id, message_id, admin_markup())
            elif data == "admin_links":
                bot.send_message(chat_id, refs_text(), parse_mode='HTML')
            elif data == "admin_logs":
                lines = tail_log(15)
                body = "\n".join(lines) if lines else "Пока пусто."
                bot.send_message(chat_id, f"📋 <b>Последние действия</b>\n\n<pre>{h(body)[-3800:]}</pre>", parse_mode='HTML')
            elif data == "admin_backup":
                path = backup_db_copy()
                with open(path, 'rb') as f:
                    bot.send_document(chat_id, f, visible_file_name="music_bot.db", caption="💾 Копия базы данных")
            elif data == "admin_logfile":
                if os.path.exists(LOG_FILE):
                    with open(LOG_FILE, 'rb') as f:
                        bot.send_document(chat_id, f, caption="📄 Файл логов")
                else:
                    bot.send_message(chat_id, "Файл логов пока не создан.")
            return

        # --- поиск и загрузка ---
        if data.startswith("dl_"):
            parts = data.split("_")
            if len(parts) != 4:  # кнопки от старых версий
                bot.send_message(chat_id, MSG_EXPIRED_SEARCH)
                return
            _, search_id, index, req_user_id = parts
            if str(user_id) != req_user_id:
                return
            search = user_search_cache.get(user_id)
            if not search or search['id'] != int(search_id) or int(index) >= len(search['entries']):
                bot.send_message(chat_id, MSG_EXPIRED_SEARCH)
                return
            entry = search['entries'][int(index)]
            threading.Thread(target=run_download, args=(chat_id, call.from_user, message_id, entry), daemon=True).start()
            return

        if data.startswith("back_search_"):
            if str(user_id) != data.split("_")[2]:
                return
            text, markup = generate_search_message(user_id)
            if text:
                bot.send_message(chat_id, text, parse_mode='HTML', reply_markup=markup)
            else:
                bot.send_message(chat_id, MSG_EXPIRED_SEARCH)
            return

        if data == "back_to_menu":
            bot.delete_message(chat_id, message_id)
            return

        # --- действия с треком ---
        if data.startswith(("lyrics_", "ed_", "fav_track_")):
            parts = data.split("_")
            req_user_id, msg_id = parts[-2], int(parts[-1])
            if str(user_id) != req_user_id:
                return
            track = get_track(user_id, msg_id)
            if not track:
                bot.send_message(chat_id, MSG_EXPIRED_TRACK)
                return

            if parts[0] == "lyrics":
                send_lyrics(chat_id, call.message, track)
            elif parts[0] == "fav":
                added = add_to_favorites(user_id, f"{track['performer']} - {track['title']}")
                bot.send_message(chat_id, "❤️ Добавил в избранное!" if added else "💛 Этот трек уже в избранном.")
            else:
                action = parts[1]
                prompts = {
                    "title": "✏️ Отправь новое название трека (или /cancel):",
                    "artist": "👤 Отправь нового автора (или /cancel):",
                    "cover": "🖼 Отправь новую фотографию для обложки (или /cancel):",
                }
                waiting[user_id] = {'action': action, 'msg_id': msg_id, 'ts': time.time()}
                bot.send_message(chat_id, prompts[action])
            return

        # --- профиль ---
        if data == "profile_back":
            text, markup = profile_view(user_id)
            safe_edit(text, chat_id, message_id, markup)
        elif data == "history":
            history = get_history(user_id)
            body = "\n".join(f"• {h(short(item or 'Unknown', 80))}" for item in history) if history else "Пока пусто."
            safe_edit(f"📜 <b>Последние треки</b>\n\n{body}", chat_id, message_id, back_to_profile_markup())
        elif data == "show_favorites":
            favs = get_favorites(user_id)
            body = "\n".join(f"• {h(short(item, 80))}" for item in favs) if favs else "Пока пусто. Жми «❤️ В избранное» под треком."
            clear_button = types.InlineKeyboardButton("🗑 Очистить", callback_data="clear_favorites") if favs else None
            safe_edit(f"❤️ <b>Избранное</b>\n\n{body}", chat_id, message_id, back_to_profile_markup(clear_button))
        elif data == "clear_favorites":
            clear_favorites(user_id)
            safe_edit("🗑 Избранное очищено.", chat_id, message_id, back_to_profile_markup())
    except Exception as e:
        print(f"[CALLBACK] {data}: {e}")


# =====================================================================
#  АУДИО, ГОЛОСОВЫЕ И ОБЛОЖКА
# =====================================================================
def shazam_worker(message):
    work_dir = None
    try:
        media = message.voice or message.video_note or message.audio
        file_info = bot.get_file(media.file_id)
        downloaded = bot.download_file(file_info.file_path)
        ext = os.path.splitext(file_info.file_path)[1] or '.mp3'
        work_dir = make_temp_dir()
        input_file = os.path.join(work_dir, f"input{ext}")
        with open(input_file, 'wb') as f:
            f.write(downloaded)
        process_shazam(input_file, message)
    except Exception as e:
        print(f"[ОШИБКА ФАЙЛА] {e}")
        bot.reply_to(message, "⚠️ Не получилось обработать файл. Попробуй ещё раз.")
    finally:
        if work_dir:
            shutil.rmtree(work_dir, ignore_errors=True)


def edit_intake(message):
    """Принимает mp3/m4a в режиме редактора и возвращает его с кнопками правки."""
    chat_id = message.chat.id
    user = message.from_user
    try:
        if message.content_type == 'audio':
            media = message.audio
            title, performer = media.title, media.performer
        else:
            media = message.document
            title = performer = None
        file_name = media.file_name or ""
        if media.file_size and media.file_size > 20 * 1024 * 1024:
            bot.reply_to(message, "📦 Файл больше 20 МБ: Telegram не даёт боту скачивать такие файлы, "
                                  "а для смены названия это нужно. Отправь файл поменьше.")
            return
        if not (title and performer):
            parsed_title, parsed_performer = clean_metadata(title or os.path.splitext(file_name)[0] or "Без названия",
                                                            performer or "Unknown")
            title = title or parsed_title
            performer = performer or parsed_performer
        title, performer = title[:120], performer[:120]

        status = bot.reply_to(message, "⏳ Принимаю трек…")
        if message.content_type == 'audio':
            sent = bot.send_audio(chat_id, media.file_id, caption=CAPTION, timeout=60)
        else:
            audio = BytesIO(bot.download_file(bot.get_file(media.file_id).file_path))
            audio.name = file_name or "track.mp3"
            sent = send_audio_safe(chat_id, audio, title, performer)
        register_track(chat_id, user.id, sent, title, performer)
        waiting.pop(user.id, None)
        safe_edit(f"✅ <b>Трек получил!</b>\n🎵 {h(performer)} — {h(title)}\n\n"
                  "Жми кнопки под треком: ✏️ Название, 👤 Автор или 🖼 Обложка.", chat_id, status.message_id)
        write_log(user.username, user.id, "Редактор", f"{performer} - {title}", "Файл получен")
    except Exception as e:
        print(f"[ОШИБКА РЕДАКТОРА (ФАЙЛ)] {e}")
        bot.reply_to(message, "😔 Не получилось принять файл. Попробуй ещё раз или отправь другой.")


@bot.message_handler(content_types=['document'])
def handle_document(message):
    state = get_waiting(message.from_user.id)
    if not state or state['action'] != 'edit_audio':
        return
    doc = message.document
    ext = os.path.splitext(doc.file_name or "")[1].lower()
    if ext not in ('.mp3', '.m4a') and (doc.mime_type or '') not in ('audio/mpeg', 'audio/mp4', 'audio/x-m4a'):
        bot.reply_to(message, "📎 Поддерживаются mp3 и m4a. Отправь подходящий файл или нажми /cancel.")
        return
    threading.Thread(target=edit_intake, args=(message,), daemon=True).start()


@bot.message_handler(content_types=['voice', 'video_note', 'audio'])
def handle_voice(message):
    if message.chat.type != 'private':
        return   # в группах не распознаём каждое голосовое
    state = get_waiting(message.from_user.id)
    if state and state['action'] == 'edit_audio':
        if message.content_type == 'audio':
            threading.Thread(target=edit_intake, args=(message,), daemon=True).start()
        else:
            bot.reply_to(message, "📎 Для редактора нужен аудиофайл (mp3), а не голосовое. Отправь трек или /cancel.")
        return
    media = message.voice or message.video_note or message.audio
    if media.file_size and media.file_size > 20 * 1024 * 1024:
        bot.reply_to(message, "📦 Файл больше 20 МБ. Отправь фрагмент покороче (хватит 10–20 секунд).")
        return
    add_user(message.from_user.id, message.from_user.username)
    if too_fast(message.from_user.id):
        bot.reply_to(message, MSG_FLOOD)
        return
    threading.Thread(target=shazam_worker, args=(message,), daemon=True).start()


@bot.message_handler(content_types=['photo'])
def handle_photo(message):
    user_id = message.from_user.id
    state = get_waiting(user_id)
    if not state or state['action'] != 'cover':
        return
    waiting.pop(user_id, None)
    status = bot.reply_to(message, "⏳ Меняю обложку…")
    try:
        file_info = bot.get_file(message.photo[-1].file_id)
        cover = bot.download_file(file_info.file_path)
        apply_track_edit(message.chat.id, user_id, state['msg_id'], cover_bytes=cover)
        bot.edit_message_text("✅ Готово! Обложка обновлена.", message.chat.id, status.message_id)
    except UserError as e:
        safe_edit(str(e), message.chat.id, status.message_id)
    except Exception as e:
        print(f"[ОШИБКА ОБЛОЖКИ] {e}")
        safe_edit("😔 Не удалось поменять обложку. Файлы больше 20 МБ изменить нельзя.",
                  message.chat.id, status.message_id)


# =====================================================================
#  ИНЛАЙН
# =====================================================================
def build_inline_article(entry):
    title, performer = clean_metadata(entry['title'], entry['uploader'])
    content = types.InputTextMessageContent(
        message_text=f"⏳ <b>Загрузка…</b>\n🎵 <b>{h(performer)} — {h(title)}</b>", parse_mode='HTML')
    kwargs = dict(id=entry['key'], title=short(f"{performer} — {title}", 60),
                  description=f"⏱ {format_duration(entry['duration'])} · нажми, чтобы отправить в чат",
                  input_message_content=content, reply_markup=inline_loading_markup())
    if entry.get('thumb'):
        try:
            return types.InlineQueryResultArticle(**kwargs, thumbnail_url=entry['thumb'])
        except TypeError:  # старая версия библиотеки
            return types.InlineQueryResultArticle(**kwargs, thumb_url=entry['thumb'])
    return types.InlineQueryResultArticle(**kwargs)


@bot.inline_handler(lambda query: len(query.query.strip()) > 2)
def query_text(inline_query):
    try:
        query = inline_query.query.strip()[:100]
        entries = search_tracks(query.replace('-', ' ').strip())[:INLINE_RESULTS]
        if not entries:
            nothing = types.InlineQueryResultArticle(
                id='none', title="😕 Ничего не нашёл", description="Попробуй изменить запрос",
                input_message_content=types.InputTextMessageContent(
                    message_text=f"😕 По запросу «{h(query)}» ничего не нашлось.", parse_mode='HTML'))
            bot.answer_inline_query(inline_query.id, [nothing], cache_time=5)
            return
        for entry in entries:
            remember_inline_entry(entry)
        bot.answer_inline_query(inline_query.id, [build_inline_article(e) for e in entries],
                                cache_time=120, is_personal=False)
    except Exception as e:
        print(f"[ИНЛАЙН] {e}")


@bot.chosen_inline_handler(func=lambda chosen: True)
def chosen_inline(chosen):
    """Человек выбрал трек в инлайн-окне: качаем и заменяем сообщение «Загрузка…» самим треком."""
    inline_id = chosen.inline_message_id
    if not inline_id:
        print("[ИНЛАЙН] нет inline_message_id: в @BotFather включи /setinlinefeedback (Enabled / 100%)")
        return
    entry = inline_entries.get(chosen.result_id)
    if not entry:
        safe_edit_inline("⌛ Результат устарел. Начни поиск заново.", inline_id)
        return
    threading.Thread(target=run_inline_download, args=(chosen.from_user, inline_id, entry), daemon=True).start()


# =====================================================================
#  ФОНОВАЯ УБОРКА И ЗАПУСК
# =====================================================================
def janitor():
    """Раз в 10 минут чистит старые временные папки и устаревшие кэши."""
    while True:
        time.sleep(600)
        try:
            now = time.time()
            if os.path.isdir(DOWNLOADS):
                for name in os.listdir(DOWNLOADS):
                    path = os.path.join(DOWNLOADS, name)
                    if now - os.path.getmtime(path) > 1800:
                        shutil.rmtree(path, ignore_errors=True) if os.path.isdir(path) else os.remove(path)
            for uid in [u for u, s in user_search_cache.items() if now - s['ts'] > 1800]:
                user_search_cache.pop(uid, None)
            for key in [k for k, v in search_ttl_cache.items() if now - v[0] > SEARCH_TTL_SEC]:
                search_ttl_cache.pop(key, None)
            for uid in [u for u, s in waiting.items() if now - s['ts'] > WAIT_TTL_SEC]:
                waiting.pop(uid, None)
            for uid in [u for u, t in last_action.items() if now - t > 3600]:
                last_action.pop(uid, None)
        except Exception as e:
            print(f"[JANITOR] {e}")


def setup_bot_profile():
    try:
        bot.set_my_commands([
            types.BotCommand("start", "Запустить бота"),
            types.BotCommand("help", "Как пользоваться"),
            types.BotCommand("cancel", "Отменить действие"),
        ])
        bot.set_my_short_description("🎵 Скачать музыку в mp3 по названию. Shazam по аудио, тексты песен, инлайн-режим. Бесплатно")
        bot.set_my_description(
            "🎵 Бот для поиска и скачивания музыки в mp3.\n\n"
            "🔎 Напиши название песни или пришли ссылку на YouTube/SoundCloud\n"
            "🎤 Shazam: отправь голосовое или аудио, и я найду, что играет\n"
            "📜 Тексты песен, редактор названия, автора и обложки\n"
            f"⚡ Инлайн-режим: набери {BOT_USERNAME} в любом чате\n\n"
            "Скачать песню, mp3, music downloader, song finder. Быстро и бесплатно.")
    except Exception as e:
        print(f"[ПРОФИЛЬ БОТА] {e}")


if __name__ == '__main__':
    clear_old_files()
    init_db()
    threading.Thread(target=janitor, daemon=True).start()
    if SET_PROFILE_TEXTS:
        setup_bot_profile()
    print(f"✅ Бот версии {VERSION} успешно запущен! Админ-панель: /admin", flush=True)
    bot.infinity_polling(skip_pending=True, timeout=20, long_polling_timeout=20)
