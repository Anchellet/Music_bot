"""Настройки, переменные окружения и общее состояние бота."""
import itertools
import math
import os
import threading
from concurrent.futures import ThreadPoolExecutor

import telebot

from state import SynchronizedDict, SynchronizedOrderedDict


def _int_env(name, default, minimum=1):
    raw = os.environ.get(name)
    try:
        value = int(raw) if raw is not None else default
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    return value


def _float_env(name, default, minimum=0.0):
    raw = os.environ.get(name)
    try:
        value = float(raw) if raw is not None else default
    except ValueError as exc:
        raise ValueError(f"{name} must be a number") from exc
    if not math.isfinite(value) or value < minimum:
        raise ValueError(f"{name} must be a finite number >= {minimum}")
    return value


def _bool_env(name, default):
    raw = os.environ.get(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be one of: true/false, 1/0, yes/no, on/off")


BOT_TOKEN = os.environ.get("BOT_TOKEN")
if not BOT_TOKEN:
    raise SystemExit("Не задана переменная окружения BOT_TOKEN (токен бота от @BotFather)")


AUDD_API_TOKEN = os.environ.get("AUDD_API_TOKEN")          # нужен только для Shazam


BOT_USERNAME = os.environ.get("BOT_USERNAME", "@anchelletmusic_bot")


ADMIN_ID = _int_env("ADMIN_ID", 1684026167)


DATA_DIR = os.environ.get("DATA_DIR", ".")                 # папка для базы и логов (/data на Blitz)


os.makedirs(DATA_DIR, exist_ok=True)


DB_FILE = os.path.join(DATA_DIR, "music_bot.db")

DB_WAL = _bool_env("DB_WAL", True)        # режим WAL у SQLite; если на хостинге с ним проблемы, задай DB_WAL=false

LOG_FILE = os.path.join(DATA_DIR, "bot_logs.txt")


DOWNLOADS = "downloads"


VERSION = "1.7"


MAX_FILE_SIZE_MB = _int_env("MAX_FILE_SIZE_MB", 49)            # лимит Telegram для ботов - 50 МБ


MAX_DURATION_SEC = _int_env("MAX_DURATION_SEC", 15 * 60)       # дольше 15 минут не качаем


MAX_PARALLEL_DOWNLOADS = _int_env("MAX_PARALLEL_DOWNLOADS", 3)


MAX_TRACKS_IN_MEMORY = _int_env("MAX_TRACKS_IN_MEMORY", 300)


SEARCH_TTL_SEC = _int_env("SEARCH_TTL_SEC", 600)             # кэш результатов поиска


WAIT_TTL_SEC = _int_env("WAIT_TTL_SEC", 300)               # сколько ждём новое название/автора/обложку


FLOOD_GAP_SEC = _float_env("FLOOD_GAP_SEC", 1.5)              # пауза между запросами одного человека


LOG_MAX_BYTES = 5 * 1024 * 1024


SET_PROFILE_TEXTS = False        # НЕ менять описание бота и список команд при запуске (всё берётся из BotFather)


NOTIFY_ADMIN_ERRORS = _bool_env("NOTIFY_ADMIN_ERRORS", True)       # присылать админу в бота сообщения об ошибках


RELEASE_CHECK_EVERY = 6 * 3600   # как часто проверять новинки у исполнителей, на которых есть подписки


MAX_PLAYLISTS = 20               # плейлистов у одного человека


MAX_PLAYLIST_TRACKS = 100        # треков в одном плейлисте
BACKUP_EVERY_HOURS = 24          # как часто бот присылает админу копию базы
BACKUP_KEEP = 3                  # сколько копий хранить на диске
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
PLAYLIST_CHUNK = 10              # треков за одно нажатие при скачивании плейлиста по ссылке
PLAYLIST_FETCH_MAX = 100         # сколько треков плейлиста по ссылке показываем
BULK_DAILY_LIMIT = 60            # треков в сутки через скачивание плейлистов по ссылке
PREMIUM_EMOJI = _bool_env("PREMIUM_EMOJI", True)              # заменять эмодзи на премиум (работает, когда добавлены наборы через /emojipack)
PREMIUM_EMOJI_BUTTONS = _bool_env("PREMIUM_EMOJI_BUTTONS", True)      # ставить премиум-иконки на inline-кнопки
QUIZ_ENABLED = _bool_env("QUIZ_ENABLED", True)              # общий выключатель викторины для всего бота
QUIZ_ROUND_SEC = 60              # время на ответ
QUIZ_SERIES = 5                  # вопросов в игре в личном чате
QUIZ_FREQUENCIES = (1, 3, 6, 12, 24)   # варианты частоты автовикторин, в часах


DUEL_QUESTIONS = 5              # вопросов в дуэли


DUEL_EXPIRE_HOURS = 48          # через сколько часов недоигранная дуэль или неотвеченный вызов закрываются


PLAYLIST_PAGE = 8                # сколько треков показывать на странице плейлиста


CAPTION = f"🎵 Скачано в {BOT_USERNAME}"


INLINE_CAPTION = f"🎵 Скачано из {BOT_USERNAME}"   # подпись под треком, отправленным через инлайн


INLINE_RESULTS = 5                                 # сколько треков показывать в инлайн-окне


# Куда бот временно загружает файл, чтобы получить file_id для инлайн-сообщения.
# По умолчанию это личка админа. Лучше свой приватный канал: добавь туда бота админом
# и укажи id канала (вида -100...) в переменной окружения STORAGE_CHAT_ID.
STORAGE_CHAT_ID = int(os.environ.get("STORAGE_CHAT_ID", str(ADMIN_ID)))


BOT_THREADS = _int_env("BOT_THREADS", 8)
POOL_WORKERS = _int_env("POOL_WORKERS", 4)
bot = telebot.TeleBot(BOT_TOKEN, threaded=True, num_threads=BOT_THREADS)


# Состояние в памяти
user_search_cache = SynchronizedDict()                 # user_id -> {'id', 'query', 'entries', 'ts'}


user_tracks_data = SynchronizedOrderedDict()       # (user_id, msg_id) -> данные трека


waiting = SynchronizedDict()                           # user_id -> {'action', 'msg_id', 'ts'}


admin_states = SynchronizedDict()


search_ttl_cache = SynchronizedDict()                  # запрос -> (время, результаты)


last_action = SynchronizedDict()                       # user_id -> время последнего запроса


busy = set()


busy_lock = threading.Lock()


search_counter = itertools.count(1)


download_slots = threading.BoundedSemaphore(MAX_PARALLEL_DOWNLOADS)


pool = ThreadPoolExecutor(max_workers=POOL_WORKERS, thread_name_prefix="music-bot")


inline_entries = SynchronizedOrderedDict()         # id инлайн-результата -> трек (чтобы скачать после выбора)


class DownloadCancelled(Exception):
    """Raised when a user cancels an active download."""


class UserError(Exception):
    """Ошибка с готовым текстом для пользователя."""


quiz_rounds = SynchronizedDict()        # id раунда -> состояние
quiz_active = SynchronizedDict()        # chat_id -> id идущего раунда
bulk_jobs = SynchronizedDict()          # user_id -> состояние скачивания плейлиста

