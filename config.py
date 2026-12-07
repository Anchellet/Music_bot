"""Настройки, переменные окружения и общее состояние бота."""
import itertools
import os
import threading
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

import telebot


BOT_TOKEN = os.environ["BOT_TOKEN"]


AUDD_API_TOKEN = os.environ.get("AUDD_API_TOKEN")          # нужен только для Shazam


BOT_USERNAME = os.environ.get("BOT_USERNAME", "@anchelletmusic_bot")


ADMIN_ID = int(os.environ.get("ADMIN_ID", "1684026167"))


DATA_DIR = os.environ.get("DATA_DIR", ".")                 # папка для базы и логов (/data на Blitz)


os.makedirs(DATA_DIR, exist_ok=True)


DB_FILE = os.path.join(DATA_DIR, "music_bot.db")

DB_WAL = DB_FILE + "-wal"        # файл журнала SQLite (режим WAL)

LOG_FILE = os.path.join(DATA_DIR, "bot_logs.txt")


DOWNLOADS = "downloads"


VERSION = "1.6"


MAX_FILE_SIZE_MB = 49            # лимит Telegram для ботов - 50 МБ


MAX_DURATION_SEC = 15 * 60       # дольше 15 минут не качаем


MAX_PARALLEL_DOWNLOADS = 3       # одновременных загрузок (бережём память и процессор)


MAX_TRACKS_IN_MEMORY = 300


SEARCH_TTL_SEC = 600             # кэш результатов поиска


WAIT_TTL_SEC = 300               # сколько ждём новое название/автора/обложку


FLOOD_GAP_SEC = 1.5              # пауза между запросами одного человека


LOG_MAX_BYTES = 5 * 1024 * 1024


SET_PROFILE_TEXTS = False        # НЕ менять описание бота и список команд при запуске (всё берётся из BotFather)


NOTIFY_ADMIN_ERRORS = True       # присылать админу в бота сообщения об ошибках


RELEASE_CHECK_EVERY = 6 * 3600   # как часто проверять новинки у исполнителей, на которых есть подписки


MAX_PLAYLISTS = 20               # плейлистов у одного человека


MAX_PLAYLIST_TRACKS = 100        # треков в одном плейлисте
BACKUP_EVERY_HOURS = 24          # как часто бот присылает админу копию базы
BACKUP_KEEP = 3                  # сколько копий хранить на диске
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
PLAYLIST_CHUNK = 10              # треков за одно нажатие при скачивании плейлиста по ссылке
PLAYLIST_FETCH_MAX = 100         # сколько треков плейлиста по ссылке показываем
BULK_DAILY_LIMIT = 60            # треков в сутки через скачивание плейлистов по ссылке
PREMIUM_EMOJI = True              # заменять эмодзи на премиум (работает, когда добавлены наборы через /emojipack)
PREMIUM_EMOJI_BUTTONS = True      # ставить премиум-иконки на inline-кнопки
QUIZ_ENABLED = True              # общий выключатель викторины для всего бота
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


inline_entries = OrderedDict()         # id инлайн-результата -> трек (чтобы скачать после выбора)


class UserError(Exception):
    """Ошибка с готовым текстом для пользователя."""


quiz_rounds = {}        # id раунда -> состояние
quiz_active = {}        # chat_id -> id идущего раунда
bulk_jobs = {}          # user_id -> состояние скачивания плейлиста
