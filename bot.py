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
import random
import traceback
from collections import Counter, OrderedDict, deque
from concurrent.futures import ThreadPoolExecutor
from html import escape
from io import BytesIO
from urllib.parse import quote, urlparse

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

VERSION = "1.3"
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
yt_blocked_until = 0.0                 # YouTube временно не отдаёт треки -> идём в SoundCloud
inline_entries = OrderedDict()         # id инлайн-результата -> трек (чтобы скачать после выбора)


class UserError(Exception):
    """Ошибка с готовым текстом для пользователя."""


# =====================================================================
#  ТЕКСТЫ
# =====================================================================
# =====================================================================
#  ЯЗЫКИ И ТЕКСТЫ (ru / en / uk)
# =====================================================================
DEFAULT_LANG = 'ru'
LANGS = {'ru': '🇷🇺 Русский', 'en': '🇬🇧 English', 'uk': '🇺🇦 Українська'}
LANG_ORDER = ('ru', 'en', 'uk')
user_langs = {}          # user_id -> язык (кэш настоящих значений из базы)

_T = {
    # --- главное меню ---
    'm_search': ("🎵 Поиск музыки", "🎵 Music search", "🎵 Пошук музики"),
    'm_shazam': ("🎤 Shazam (по аудио)", "🎤 Shazam (by audio)", "🎤 Shazam (за аудіо)"),
    'm_edit': ("✏️ Редактировать названия", "✏️ Edit track names", "✏️ Редагувати назви"),
    'm_playlists': ("🎼 Плейлисты", "🎼 Playlists", "🎼 Плейлисти"),
    'm_suggest': ("💡 Предложения послушать", "💡 Suggestions for you", "💡 Пропозиції послухати"),
    'm_profile': ("👤 Мой профиль", "👤 My profile", "👤 Мій профіль"),
    'm_top': ("🔥 Топ запросов", "🔥 Top requests", "🔥 Топ запитів"),
    'm_help': ("❓ Помощь", "❓ Help", "❓ Допомога"),

    # --- приветствие и помощь ---
    'welcome': (
        "🎶 <b>Привет, {name}! Я музыкальный бот.</b>\n\nВот что я умею:\n"
        "🔎 Найти и скачать трек: просто напиши название или пришли ссылку\n"
        "🎤 Узнать песню по записи: отправь голосовое или аудио\n"
        "📜 Показать текст песни и ℹ️ рассказать об исполнителе\n"
        "🎼 Плейлисты и общий плейлист для групп\n"
        "💡 Подобрать, что послушать\n"
        "🏆 Достижения и 🔔 уведомления о новинках\n"
        "⚡ Работать в любом чате: набери {bot} и название\n\n<i>Версия {version}</i>",
        "🎶 <b>Hi, {name}! I'm a music bot.</b>\n\nWhat I can do:\n"
        "🔎 Find and download a track: just type a name or send a link\n"
        "🎤 Recognize a song: send a voice message or audio\n"
        "📜 Show lyrics and ℹ️ tell you about the artist\n"
        "🎼 Playlists and a shared playlist for groups\n"
        "💡 Suggest what to listen to\n"
        "🏆 Achievements and 🔔 new release alerts\n"
        "⚡ Work in any chat: type {bot} and a song name\n\n<i>Version {version}</i>",
        "🎶 <b>Привіт, {name}! Я музичний бот.</b>\n\nОсь що я вмію:\n"
        "🔎 Знайти й завантажити трек: просто напиши назву або надішли посилання\n"
        "🎤 Впізнати пісню за записом: надішли голосове або аудіо\n"
        "📜 Показати текст пісні та ℹ️ розповісти про виконавця\n"
        "🎼 Плейлисти та спільний плейлист для груп\n"
        "💡 Підібрати, що послухати\n"
        "🏆 Досягнення та 🔔 сповіщення про новинки\n"
        "⚡ Працювати в будь-якому чаті: набери {bot} і назву\n\n<i>Версія {version}</i>"),
    'help': (
        "💡 <b>Как мной пользоваться</b>\n\n"
        "🔎 <b>Поиск.</b> Напиши название трека или «автор + название».\n"
        "🔗 <b>Ссылка.</b> Пришли ссылку на YouTube или SoundCloud.\n"
        "🎤 <b>Shazam.</b> Отправь голосовое или аудио с играющей музыкой.\n"
        "✏️ <b>Редактор.</b> Меню «Редактировать названия»: поменяю название, автора и обложку.\n"
        "📜 <b>Текст песни</b> и ℹ️ <b>об исполнителе</b>: кнопки под треком.\n"
        "🎼 <b>Плейлисты.</b> Кнопка «➕ В плейлист» под треком или пункт меню «Плейлисты».\n"
        "💡 <b>Предложения.</b> Подборка по твоим прошлым поискам.\n"
        "🔔 <b>Новинки.</b> В карточке исполнителя нажми «Следить за новинками».\n"
        "🏆 <b>Достижения</b> и 🌐 <b>язык</b>: в профиле или командой /lang.\n"
        "⚡ <b>Инлайн.</b> В любом чате набери {bot} и название.\n\n"
        "👥 <b>В группах:</b>\n/song название: найти трек\n/playlist: общий плейлист группы\n"
        "/add: ответом на аудио, чтобы добавить его в общий плейлист\n/artist имя: об исполнителе\n\n"
        "✖️ /cancel отменяет текущее действие.",
        "💡 <b>How to use me</b>\n\n"
        "🔎 <b>Search.</b> Type a track name or «artist + title».\n"
        "🔗 <b>Link.</b> Send a YouTube or SoundCloud link.\n"
        "🎤 <b>Shazam.</b> Send a voice message or audio with music playing.\n"
        "✏️ <b>Editor.</b> Use «Edit track names»: I'll change the title, artist and cover.\n"
        "📜 <b>Lyrics</b> and ℹ️ <b>artist info</b>: buttons under a track.\n"
        "🎼 <b>Playlists.</b> The «➕ Add to playlist» button under a track or the «Playlists» menu item.\n"
        "💡 <b>Suggestions.</b> Picks based on your past searches.\n"
        "🔔 <b>New releases.</b> On an artist card tap «Follow new releases».\n"
        "🏆 <b>Achievements</b> and 🌐 <b>language</b>: in your profile or with /lang.\n"
        "⚡ <b>Inline.</b> In any chat type {bot} and a song name.\n\n"
        "👥 <b>In groups:</b>\n/song name: find a track\n/playlist: the group's shared playlist\n"
        "/add: reply to an audio to add it to the shared playlist\n/artist name: artist info\n\n"
        "✖️ /cancel cancels the current action.",
        "💡 <b>Як мною користуватися</b>\n\n"
        "🔎 <b>Пошук.</b> Напиши назву треку або «автор + назва».\n"
        "🔗 <b>Посилання.</b> Надішли посилання на YouTube або SoundCloud.\n"
        "🎤 <b>Shazam.</b> Надішли голосове або аудіо з музикою.\n"
        "✏️ <b>Редактор.</b> Меню «Редагувати назви»: змінюю назву, автора й обкладинку.\n"
        "📜 <b>Текст пісні</b> та ℹ️ <b>про виконавця</b>: кнопки під треком.\n"
        "🎼 <b>Плейлисти.</b> Кнопка «➕ До плейлиста» під треком або пункт меню «Плейлисти».\n"
        "💡 <b>Пропозиції.</b> Добірка за твоїми минулими пошуками.\n"
        "🔔 <b>Новинки.</b> У картці виконавця натисни «Стежити за новинками».\n"
        "🏆 <b>Досягнення</b> та 🌐 <b>мова</b>: у профілі або командою /lang.\n"
        "⚡ <b>Інлайн.</b> У будь-якому чаті набери {bot} і назву.\n\n"
        "👥 <b>У групах:</b>\n/song назва: знайти трек\n/playlist: спільний плейлист групи\n"
        "/add: відповіддю на аудіо, щоб додати його до спільного плейлиста\n/artist ім'я: про виконавця\n\n"
        "✖️ /cancel скасовує поточну дію."),

    # --- общие сообщения ---
    'not_found': ("😕 <b>Ничего не нашёл.</b>\nПопробуй изменить запрос или написать «автор + название».",
                  "😕 <b>Nothing found.</b>\nTry changing the query or type «artist + title».",
                  "😕 <b>Нічого не знайшов.</b>\nСпробуй змінити запит або написати «автор + назва»."),
    'search_error': ("⚠️ <b>Поиск сейчас не отвечает.</b>\nПопробуй ещё раз через минуту.",
                     "⚠️ <b>Search is not responding.</b>\nTry again in a minute.",
                     "⚠️ <b>Пошук зараз не відповідає.</b>\nСпробуй ще раз за хвилину."),
    'expired_search': ("⌛ Список устарел. Отправь запрос ещё раз.",
                       "⌛ This list has expired. Send your request again.",
                       "⌛ Список застарів. Надішли запит ще раз."),
    'expired_track': ("⌛ Данные трека устарели. Скачай его заново.",
                      "⌛ Track data has expired. Download it again.",
                      "⌛ Дані треку застаріли. Завантаж його знову."),
    'busy': ("⏳ Я ещё скачиваю твой предыдущий трек. Дождись его.",
             "⏳ I'm still downloading your previous track. Please wait.",
             "⏳ Я ще завантажую твій попередній трек. Зачекай."),
    'flood': ("🐢 Не так быстро! Подожди пару секунд.",
              "🐢 Not so fast! Wait a couple of seconds.",
              "🐢 Не так швидко! Зачекай пару секунд."),
    'dl_failed': ("😔 <b>Не получилось скачать этот трек.</b>\nВыбери другой вариант из списка или попробуй чуть позже.",
                  "😔 <b>Couldn't download this track.</b>\nPick another option from the list or try again later.",
                  "😔 <b>Не вдалося завантажити цей трек.</b>\nОбери інший варіант зі списку або спробуй трохи пізніше."),
    'too_long': ("⏱ Трек длиннее {mins} минут. Такие я не качаю.",
                 "⏱ The track is longer than {mins} minutes. I don't download those.",
                 "⏱ Трек довший за {mins} хвилин. Такі я не завантажую."),
    'cancelled': ("✖️ Отменено. Можешь отправить новый запрос.",
                  "✖️ Cancelled. You can send a new request.",
                  "✖️ Скасовано. Можеш надіслати новий запит."),

    # --- поиск и скачивание ---
    'searching': ("🔎 Ищу <b>{q}</b>…", "🔎 Searching <b>{q}</b>…", "🔎 Шукаю <b>{q}</b>…"),
    'found_hdr': ("🎧 <b>Вот что нашлось</b> по запросу «{q}»", "🎧 <b>Here's what I found</b> for “{q}”",
                  "🎧 <b>Ось що знайшлося</b> за запитом «{q}»"),
    'tap_number': ("👇 Нажми на номер, чтобы скачать", "👇 Tap a number to download", "👇 Натисни на номер, щоб завантажити"),
    'close': ("✖️ Закрыть", "✖️ Close", "✖️ Закрити"),
    'reading_link': ("🔗 <b>Читаю ссылку…</b>", "🔗 <b>Reading the link…</b>", "🔗 <b>Читаю посилання…</b>"),
    'in_cache': ("⚡ <b>Нашёл в кэше!</b>\n{header}\n\n📤 Отправляю…", "⚡ <b>Found in cache!</b>\n{header}\n\n📤 Sending…",
                 "⚡ <b>Знайшов у кеші!</b>\n{header}\n\n📤 Надсилаю…"),
    'queued': ("⏳ <b>Ты в очереди</b>\n{header}\n\nСкоро начну…", "⏳ <b>You're in the queue</b>\n{header}\n\nStarting soon…",
               "⏳ <b>Ти в черзі</b>\n{header}\n\nСкоро почну…"),
    'downloading': ("⬇️ <b>Скачиваю…</b>\n{header}\n\n{bar} {pct}%", "⬇️ <b>Downloading…</b>\n{header}\n\n{bar} {pct}%",
                    "⬇️ <b>Завантажую…</b>\n{header}\n\n{bar} {pct}%"),
    'processing': ("🎛 <b>Обрабатываю звук…</b>\n{header}\n\n{bar} 100%", "🎛 <b>Processing audio…</b>\n{header}\n\n{bar} 100%",
                   "🎛 <b>Обробляю звук…</b>\n{header}\n\n{bar} 100%"),
    'sending': ("📤 <b>Отправляю…</b>\n{header}", "📤 <b>Sending…</b>\n{header}", "📤 <b>Надсилаю…</b>\n{header}"),
    'too_big': ("📦 Файл получился слишком большим ({mb} МБ). Выбери другой вариант.",
                "📦 The file is too large ({mb} MB). Pick another option.",
                "📦 Файл вийшов завеликим ({mb} МБ). Обери інший варіант."),
    'link_bad': ("🔗 Я принимаю ссылки только на YouTube и SoundCloud.", "🔗 I only accept YouTube and SoundCloud links.",
                 "🔗 Я приймаю посилання лише на YouTube і SoundCloud."),
    'link_unreadable': ("😕 Не смог прочитать ссылку. Проверь её или напиши название трека.",
                        "😕 Couldn't read the link. Check it or type the track name.",
                        "😕 Не зміг прочитати посилання. Перевір його або напиши назву треку."),
    'link_live': ("📡 Прямые эфиры я не скачиваю.", "📡 I don't download live streams.", "📡 Прямі ефіри я не завантажую."),

    # --- кнопки под треком ---
    'b_title': ("✏️ Название", "✏️ Title", "✏️ Назва"),
    'b_artist': ("👤 Автор", "👤 Artist", "👤 Автор"),
    'b_cover': ("🖼 Обложка", "🖼 Cover", "🖼 Обкладинка"),
    'b_lyrics': ("📜 Текст песни", "📜 Lyrics", "📜 Текст пісні"),
    'b_fav': ("❤️ В избранное", "❤️ Favorite", "❤️ В обране"),
    'b_back': ("⬅️ Назад к поиску", "⬅️ Back to search", "⬅️ Назад до пошуку"),
    'b_playlist': ("➕ В плейлист", "➕ Add to playlist", "➕ До плейлиста"),
    'b_group_playlist': ("👥 В плейлист группы", "👥 Add to group playlist", "👥 До плейлиста групи"),
    'b_about': ("ℹ️ Об исполнителе", "ℹ️ About the artist", "ℹ️ Про виконавця"),
    'fav_added': ("❤️ Добавил в избранное!", "❤️ Added to favorites!", "❤️ Додав в обране!"),
    'fav_exists': ("💛 Этот трек уже в избранном.", "💛 This track is already in favorites.", "💛 Цей трек уже в обраному."),
    'lyr_none': ("🤷 Текст для этой песни не найден. Попробуй поправить название или автора.",
                 "🤷 Lyrics for this song weren't found. Try fixing the title or artist.",
                 "🤷 Текст для цієї пісні не знайдено. Спробуй виправити назву або автора."),
    'lyr_down': ("⚠️ Сервисы текстов сейчас не отвечают. Попробуй позже.",
                 "⚠️ Lyrics services aren't responding. Try again later.",
                 "⚠️ Сервіси текстів зараз не відповідають. Спробуй пізніше."),

    # --- профиль ---
    'profile': ("👤 <b>Твой профиль</b>\n\n🆔 ID: <code>{uid}</code>\n📅 С нами с: <b>{since}</b>\n"
                "🎵 Скачано треков: <b>{tracks}</b>\n❤️ В избранном: <b>{favs}</b>\n🎼 Плейлистов: <b>{pls}</b>\n"
                "🏆 Достижений: <b>{ach}/{ach_total}</b>\n🔥 Серия дней: <b>{streak}</b>",
                "👤 <b>Your profile</b>\n\n🆔 ID: <code>{uid}</code>\n📅 With us since: <b>{since}</b>\n"
                "🎵 Tracks downloaded: <b>{tracks}</b>\n❤️ Favorites: <b>{favs}</b>\n🎼 Playlists: <b>{pls}</b>\n"
                "🏆 Achievements: <b>{ach}/{ach_total}</b>\n🔥 Day streak: <b>{streak}</b>",
                "👤 <b>Твій профіль</b>\n\n🆔 ID: <code>{uid}</code>\n📅 З нами з: <b>{since}</b>\n"
                "🎵 Завантажено треків: <b>{tracks}</b>\n❤️ В обраному: <b>{favs}</b>\n🎼 Плейлистів: <b>{pls}</b>\n"
                "🏆 Досягнень: <b>{ach}/{ach_total}</b>\n🔥 Серія днів: <b>{streak}</b>"),
    'p_history': ("📜 История", "📜 History", "📜 Історія"),
    'p_favs': ("❤️ Избранное", "❤️ Favorites", "❤️ Обране"),
    'p_ach': ("🏆 Достижения", "🏆 Achievements", "🏆 Досягнення"),
    'p_subs': ("🔔 Новинки", "🔔 New releases", "🔔 Новинки"),
    'p_lang': ("🌐 Язык", "🌐 Language", "🌐 Мова"),
    'back': ("⬅️ Назад", "⬅️ Back", "⬅️ Назад"),
    'clear': ("🗑 Очистить", "🗑 Clear", "🗑 Очистити"),
    'history_title': ("📜 <b>Последние треки</b>", "📜 <b>Recent tracks</b>", "📜 <b>Останні треки</b>"),
    'empty': ("Пока пусто.", "Nothing here yet.", "Поки порожньо."),
    'favs_title': ("❤️ <b>Избранное</b>", "❤️ <b>Favorites</b>", "❤️ <b>Обране</b>"),
    'favs_empty': ("Пока пусто. Жми «❤️ В избранное» под треком.", "Nothing here yet. Tap «❤️ Favorite» under a track.",
                   "Поки порожньо. Натискай «❤️ В обране» під треком."),
    'favs_cleared': ("🗑 Избранное очищено.", "🗑 Favorites cleared.", "🗑 Обране очищено."),
    'top_title': ("🔥 <b>Популярное сейчас</b>", "🔥 <b>Popular right now</b>", "🔥 <b>Популярне зараз</b>"),
    'top_empty': ("📭 Пока нет данных. Скачай первый трек!", "📭 No data yet. Download your first track!",
                  "📭 Поки немає даних. Завантаж перший трек!"),
    'tip_search': ("🎶 Просто напиши название трека или «автор + название».", "🎶 Just type a track name or «artist + title».",
                   "🎶 Просто напиши назву треку або «автор + назва»."),
    'tip_shazam': ("🎤 Отправь голосовое сообщение или аудиофайл с играющей музыкой, и я узнаю трек.",
                   "🎤 Send a voice message or an audio file with music playing and I'll recognize the track.",
                   "🎤 Надішли голосове повідомлення або аудіофайл з музикою, і я впізнаю трек."),

    # --- редактор ---
    'edit_intro': ("✏️ <b>Редактор названий</b>\n\nОтправь мне аудиофайл (mp3 или m4a, до 20 МБ). Я верну его с кнопками, "
                   "где можно поменять <b>название</b>, <b>автора</b> и <b>обложку</b>.\n\n✖️ /cancel отменяет действие.",
                   "✏️ <b>Track editor</b>\n\nSend me an audio file (mp3 or m4a, up to 20 MB). I'll send it back with buttons "
                   "to change the <b>title</b>, <b>artist</b> and <b>cover</b>.\n\n✖️ /cancel cancels the action.",
                   "✏️ <b>Редактор назв</b>\n\nНадішли мені аудіофайл (mp3 або m4a, до 20 МБ). Я поверну його з кнопками, "
                   "де можна змінити <b>назву</b>, <b>автора</b> й <b>обкладинку</b>.\n\n✖️ /cancel скасовує дію."),
    'ed_title': ("✏️ Отправь новое название трека (или /cancel):", "✏️ Send the new track title (or /cancel):",
                 "✏️ Надішли нову назву треку (або /cancel):"),
    'ed_artist': ("👤 Отправь нового автора (или /cancel):", "👤 Send the new artist (or /cancel):",
                  "👤 Надішли нового автора (або /cancel):"),
    'ed_cover': ("🖼 Отправь новую фотографию для обложки (или /cancel):", "🖼 Send a new photo for the cover (or /cancel):",
                 "🖼 Надішли нове фото для обкладинки (або /cancel):"),
    'ed_updating': ("⏳ Обновляю трек…", "⏳ Updating the track…", "⏳ Оновлюю трек…"),
    'ed_done': ("✅ Готово! Трек обновлён.", "✅ Done! The track is updated.", "✅ Готово! Трек оновлено."),
    'ed_fail': ("😔 Не удалось обновить трек. Файлы больше 20 МБ изменить нельзя.",
                "😔 Couldn't update the track. Files over 20 MB can't be edited.",
                "😔 Не вдалося оновити трек. Файли понад 20 МБ змінити не можна."),
    'ed_wait_audio': ("📎 Жду от тебя аудиофайл. Отправь трек или нажми /cancel.",
                      "📎 Waiting for an audio file. Send a track or tap /cancel.",
                      "📎 Чекаю на аудіофайл. Надішли трек або натисни /cancel."),
    'ed_need_audio': ("📎 Для редактора нужен аудиофайл (mp3), а не голосовое. Отправь трек или /cancel.",
                      "📎 The editor needs an audio file (mp3), not a voice message. Send a track or /cancel.",
                      "📎 Для редактора потрібен аудіофайл (mp3), а не голосове. Надішли трек або /cancel."),
    'file_big': ("📦 Файл больше 20 МБ. Отправь фрагмент покороче (хватит 10–20 секунд).",
                 "📦 The file is over 20 MB. Send a shorter clip (10–20 seconds is enough).",
                 "📦 Файл більший за 20 МБ. Надішли коротший фрагмент (досить 10–20 секунд)."),

    # --- Shazam ---
    'sh_listening': ("🎧 <b>Слушаю…</b> Пытаюсь узнать, что играет.", "🎧 <b>Listening…</b> Trying to recognize what's playing.",
                     "🎧 <b>Слухаю…</b> Намагаюся впізнати, що грає."),
    'sh_found': ("✅ <b>Узнал!</b>\n🎵 {artist} — {title}\n\n🔎 Ищу, где скачать…",
                 "✅ <b>Got it!</b>\n🎵 {artist} — {title}\n\n🔎 Looking for a download…",
                 "✅ <b>Впізнав!</b>\n🎵 {artist} — {title}\n\n🔎 Шукаю, де завантажити…"),
    'sh_unavailable': ("⚙️ Распознавание сейчас недоступно. Напиши название трека текстом.",
                       "⚙️ Recognition is unavailable right now. Type the track name instead.",
                       "⚙️ Розпізнавання зараз недоступне. Напиши назву треку текстом."),
    'sh_not_found': ("🤔 <b>Не смог узнать трек.</b>\nПопробуй запись подольше (10–20 секунд) и без лишних шумов.",
                     "🤔 <b>Couldn't recognize the track.</b>\nTry a longer recording (10–20 seconds) without background noise.",
                     "🤔 <b>Не зміг впізнати трек.</b>\nСпробуй довший запис (10–20 секунд) без зайвих шумів."),
    'sh_error': ("⚠️ Не получилось распознать. Попробуй ещё раз.", "⚠️ Recognition failed. Try again.",
                 "⚠️ Не вдалося розпізнати. Спробуй ще раз."),
    'file_error': ("⚠️ Не получилось обработать файл. Попробуй ещё раз.", "⚠️ Couldn't process the file. Try again.",
                   "⚠️ Не вдалося обробити файл. Спробуй ще раз."),

    # --- плейлисты ---
    'pl_title': ("🎼 <b>Твои плейлисты</b>", "🎼 <b>Your playlists</b>", "🎼 <b>Твої плейлисти</b>"),
    'pl_empty': ("У тебя пока нет плейлистов. Создай первый или нажми «➕ В плейлист» под любым треком.",
                 "You have no playlists yet. Create one or tap «➕ Add to playlist» under any track.",
                 "У тебе поки немає плейлистів. Створи перший або натисни «➕ До плейлиста» під будь-яким треком."),
    'pl_new': ("➕ Создать плейлист", "➕ New playlist", "➕ Створити плейлист"),
    'pl_ask_name': ("✏️ Напиши название нового плейлиста (до 40 символов) или /cancel.",
                    "✏️ Send a name for the new playlist (up to 40 characters) or /cancel.",
                    "✏️ Напиши назву нового плейлиста (до 40 символів) або /cancel."),
    'pl_created': ("✅ Плейлист «{name}» создан.", "✅ Playlist “{name}” created.", "✅ Плейлист «{name}» створено."),
    'pl_added': ("✅ Добавил в плейлист «{name}».", "✅ Added to playlist “{name}”.", "✅ Додав до плейлиста «{name}»."),
    'pl_dup': ("💛 Этот трек уже в плейлисте «{name}».", "💛 This track is already in “{name}”.",
               "💛 Цей трек уже в плейлисті «{name}»."),
    'pl_full': ("📦 В плейлисте уже {n} треков, это максимум.", "📦 The playlist already has {n} tracks, that's the maximum.",
                "📦 У плейлисті вже {n} треків, це максимум."),
    'pl_limit': ("📚 Максимум {n} плейлистов. Удали ненужный.", "📚 Up to {n} playlists. Delete one you don't need.",
                 "📚 Максимум {n} плейлистів. Видали непотрібний."),
    'pl_view_hdr': ("🎼 <b>{name}</b>\nТреков: {n}", "🎼 <b>{name}</b>\nTracks: {n}", "🎼 <b>{name}</b>\nТреків: {n}"),
    'pl_view_empty': ("Пока пусто. Добавляй треки кнопкой «➕ В плейлист» под треком.",
                      "Nothing here yet. Add tracks with «➕ Add to playlist» under a track.",
                      "Поки порожньо. Додавай треки кнопкою «➕ До плейлиста» під треком."),
    'pl_send_all': ("📤 Отправить все (до 10)", "📤 Send all (up to 10)", "📤 Надіслати всі (до 10)"),
    'pl_delete': ("🗑 Удалить плейлист", "🗑 Delete playlist", "🗑 Видалити плейлист"),
    'pl_delete_ask': ("Удалить плейлист «{name}»? Это нельзя отменить.", "Delete the playlist “{name}”? This can't be undone.",
                      "Видалити плейлист «{name}»? Це не можна скасувати."),
    'pl_deleted': ("🗑 Плейлист удалён.", "🗑 Playlist deleted.", "🗑 Плейлист видалено."),
    'pl_yes': ("✅ Да, удалить", "✅ Yes, delete", "✅ Так, видалити"),
    'pl_no': ("↩️ Отмена", "↩️ Cancel", "↩️ Скасувати"),
    'pl_to_list': ("⬅️ К плейлистам", "⬅️ To playlists", "⬅️ До плейлистів"),
    'pl_pick': ("Выбери плейлист для трека:", "Choose a playlist for the track:", "Обери плейлист для треку:"),
    'pl_default_name': ("Мой плейлист", "My playlist", "Мій плейлист"),
    'pl_not_yours': ("🔒 Это не твой плейлист.", "🔒 This isn't your playlist.", "🔒 Це не твій плейлист."),
    'pl_gone': ("😕 Плейлист не найден.", "😕 Playlist not found.", "😕 Плейлист не знайдено."),
    'pl_removed': ("❌ Убрал из плейлиста.", "❌ Removed from the playlist.", "❌ Прибрав з плейлиста."),
    'pl_no_rights': ("🔒 Убрать трек может тот, кто его добавил, или админ группы.",
                     "🔒 Only the person who added the track or a group admin can remove it.",
                     "🔒 Прибрати трек може той, хто його додав, або адмін групи."),
    'gpl_name': ("Общий плейлист", "Shared playlist", "Спільний плейлист"),
    'gpl_title': ("👥 <b>Общий плейлист группы</b>\nТреков: {n}", "👥 <b>Group shared playlist</b>\nTracks: {n}",
                  "👥 <b>Спільний плейлист групи</b>\nТреків: {n}"),
    'gpl_only_group': ("👥 Эта команда работает в группах.", "👥 This command works in groups.",
                       "👥 Ця команда працює в групах."),
    'gpl_add_hint': ("↩️ Ответь командой /add на сообщение с аудио, чтобы добавить его в общий плейлист.",
                     "↩️ Reply to an audio message with /add to put it in the shared playlist.",
                     "↩️ Дай відповідь командою /add на повідомлення з аудіо, щоб додати його до спільного плейлиста."),
    'gpl_empty': ("Пока пусто. Добавляй треки кнопкой «👥 В плейлист группы» или командой /add.",
                  "Nothing here yet. Add tracks with «👥 Add to group playlist» or /add.",
                  "Поки порожньо. Додавай треки кнопкою «👥 До плейлиста групи» або командою /add."),

    # --- исполнитель, подписки, новинки ---
    'ar_not_found': ("🤷 Не нашёл информацию об этом исполнителе.", "🤷 Couldn't find info about this artist.",
                     "🤷 Не знайшов інформації про цього виконавця."),
    'ar_unavailable': ("⚠️ Сервис с информацией об исполнителях не отвечает. Попробуй позже.",
                       "⚠️ The artist info service isn't responding. Try again later.",
                       "⚠️ Сервіс з інформацією про виконавців не відповідає. Спробуй пізніше."),
    'ar_usage': ("👤 Напиши имя исполнителя: <code>/artist Имя</code>", "👤 Send an artist name: <code>/artist Name</code>",
                 "👤 Напиши ім'я виконавця: <code>/artist Ім'я</code>"),
    'ar_card': ("👤 <b>{name}</b>\n👥 Фанатов: <b>{fans}</b>\n💿 Альбомов: <b>{albums}</b>\n\n🔥 <b>Популярные треки:</b>\n{tracks}\n\n"
                "👇 Нажми на номер, чтобы найти трек",
                "👤 <b>{name}</b>\n👥 Fans: <b>{fans}</b>\n💿 Albums: <b>{albums}</b>\n\n🔥 <b>Popular tracks:</b>\n{tracks}\n\n"
                "👇 Tap a number to find the track",
                "👤 <b>{name}</b>\n👥 Фанатів: <b>{fans}</b>\n💿 Альбомів: <b>{albums}</b>\n\n🔥 <b>Популярні треки:</b>\n{tracks}\n\n"
                "👇 Натисни на номер, щоб знайти трек"),
    'ar_sub': ("🔔 Следить за новинками", "🔔 Follow new releases", "🔔 Стежити за новинками"),
    'ar_unsub': ("🔕 Не следить", "🔕 Unfollow", "🔕 Не стежити"),
    'ar_subscribed': ("🔔 Готово! Напишу, когда у {name} выйдет новинка.", "🔔 Done! I'll message you when {name} releases something new.",
                      "🔔 Готово! Напишу, коли в {name} вийде новинка."),
    'ar_unsubscribed': ("🔕 Больше не слежу за {name}.", "🔕 No longer following {name}.", "🔕 Більше не стежу за {name}."),
    'sub_title': ("🔔 <b>Новинки: твои подписки</b>\nНажми на имя, чтобы отписаться.",
                  "🔔 <b>New releases: your subscriptions</b>\nTap a name to unfollow.",
                  "🔔 <b>Новинки: твої підписки</b>\nНатисни на ім'я, щоб відписатися."),
    'sub_empty': ("🔔 Подписок пока нет. Открой «ℹ️ Об исполнителе» под треком и нажми «🔔 Следить за новинками».",
                  "🔔 No subscriptions yet. Open «ℹ️ About the artist» under a track and tap «🔔 Follow new releases».",
                  "🔔 Підписок поки немає. Відкрий «ℹ️ Про виконавця» під треком і натисни «🔔 Стежити за новинками»."),
    'rel_msg': ("🆕 <b>Новинка!</b>\n👤 {artist}\n💿 {title}\n📅 {date}\n\n{tracks}\n\n👇 Нажми на номер, чтобы найти трек",
                "🆕 <b>New release!</b>\n👤 {artist}\n💿 {title}\n📅 {date}\n\n{tracks}\n\n👇 Tap a number to find the track",
                "🆕 <b>Новинка!</b>\n👤 {artist}\n💿 {title}\n📅 {date}\n\n{tracks}\n\n👇 Натисни на номер, щоб знайти трек"),

    # --- предложения ---
    'sg_title': ("💡 <b>Что послушать</b>\nПодборка по твоим прошлым поискам:\n\n{items}\n\n👇 Нажми на номер, чтобы найти трек",
                 "💡 <b>What to listen to</b>\nPicks based on your past searches:\n\n{items}\n\n👇 Tap a number to find the track",
                 "💡 <b>Що послухати</b>\nДобірка за твоїми минулими пошуками:\n\n{items}\n\n👇 Натисни на номер, щоб знайти трек"),
    'sg_popular': ("💡 <b>Что послушать</b>\nПока мало данных о твоих вкусах, вот популярное:\n\n{items}\n\n👇 Нажми на номер, чтобы найти трек",
                   "💡 <b>What to listen to</b>\nNot enough data about your taste yet, here's what's popular:\n\n{items}\n\n👇 Tap a number to find the track",
                   "💡 <b>Що послухати</b>\nПоки мало даних про твої смаки, ось популярне:\n\n{items}\n\n👇 Натисни на номер, щоб знайти трек"),
    'sg_refresh': ("🔄 Обновить", "🔄 Refresh", "🔄 Оновити"),
    'sg_wait': ("💡 Подбираю для тебя…", "💡 Picking something for you…", "💡 Добираю для тебе…"),
    'sg_fail': ("😕 Пока нечего предложить. Поищи пару треков, и я подберу рекомендации.",
                "😕 Nothing to suggest yet. Search for a few tracks and I'll pick recommendations.",
                "😕 Поки нічого запропонувати. Пошукай кілька треків, і я підберу рекомендації."),

    # --- достижения ---
    'ach_title': ("🏆 <b>Достижения</b> ({done}/{total})\n🔥 Серия дней: <b>{streak}</b> (рекорд {best})\n",
                  "🏆 <b>Achievements</b> ({done}/{total})\n🔥 Day streak: <b>{streak}</b> (best {best})\n",
                  "🏆 <b>Досягнення</b> ({done}/{total})\n🔥 Серія днів: <b>{streak}</b> (рекорд {best})\n"),
    'ach_new': ("🏆 <b>Новое достижение!</b>\n{items}", "🏆 <b>New achievement!</b>\n{items}", "🏆 <b>Нове досягнення!</b>\n{items}"),
    'd_tracks': ("скачать треков: {n}", "download tracks: {n}", "завантажити треків: {n}"),
    'd_streak': ("слушать {n} дн. подряд", "listen {n} days in a row", "слухати {n} дн. поспіль"),
    'd_artists': ("разных исполнителей: {n}", "different artists: {n}", "різних виконавців: {n}"),
    'd_playlists': ("создать плейлистов: {n}", "create playlists: {n}", "створити плейлистів: {n}"),
    'd_pltracks': ("треков в одном плейлисте: {n}", "tracks in one playlist: {n}", "треків в одному плейлисті: {n}"),
    'd_shazam': ("узнать песен через Shazam: {n}", "recognize songs with Shazam: {n}", "впізнати пісень через Shazam: {n}"),
    'd_lyrics': ("открыть текстов песен: {n}", "open song lyrics: {n}", "відкрити текстів пісень: {n}"),
    'd_edits': ("изменить треков в редакторе: {n}", "edit tracks in the editor: {n}", "змінити треків у редакторі: {n}"),
    'd_night': ("скачать трек ночью (00:00–05:00)", "download a track at night (00:00–05:00)", "завантажити трек уночі (00:00–05:00)"),
    'a_first': ("Первый трек", "First track", "Перший трек"),
    'a_t10': ("Разогрев", "Warm-up", "Розігрів"),
    'a_t50': ("Меломан", "Music lover", "Меломан"),
    'a_t100': ("Сотка", "Hundred club", "Сотня"),
    'a_t500': ("Легенда", "Legend", "Легенда"),
    'a_streak3': ("Три дня подряд", "Three days in a row", "Три дні поспіль"),
    'a_streak7': ("Every day", "Every day", "Every day"),
    'a_streak30': ("Месяц с музыкой", "A month of music", "Місяць з музикою"),
    'a_artists10': ("Исследователь", "Explorer", "Дослідник"),
    'a_artists30': ("Коллекционер исполнителей", "Artist collector", "Колекціонер виконавців"),
    'a_pl1': ("Первый плейлист", "First playlist", "Перший плейлист"),
    'a_pltracks20': ("Коллекционер", "Collector", "Колекціонер"),
    'a_shazam5': ("Музыкальный детектив", "Music detective", "Музичний детектив"),
    'a_lyrics10': ("Любитель текстов", "Lyrics fan", "Любитель текстів"),
    'a_edits3': ("Редактор", "Editor", "Редактор"),
    'a_night': ("Ночная сова", "Night owl", "Нічна сова"),

    # --- язык ---
    'lang_title': ("🌐 <b>Выбери язык</b>", "🌐 <b>Choose a language</b>", "🌐 <b>Обери мову</b>"),
    'lang_set': ("✅ Язык: Русский", "✅ Language: English", "✅ Мова: Українська"),
    'song_usage': ("🎶 Напиши название после команды:\n<code>/song Название песни</code>",
                   "🎶 Add a song name after the command:\n<code>/song Song name</code>",
                   "🎶 Напиши назву після команди:\n<code>/song Назва пісні</code>"),
    'edit_big': ("📦 Файл больше 20 МБ: Telegram не даёт боту скачивать такие файлы, а для смены названия это нужно. Отправь файл поменьше.",
                 "📦 The file is over 20 MB: Telegram doesn't let bots download such files, and that's needed to change the title. Send a smaller file.",
                 "📦 Файл більший за 20 МБ: Telegram не дозволяє ботам завантажувати такі файли, а для зміни назви це потрібно. Надішли менший файл."),
    'edit_accepting': ("⏳ Принимаю трек…", "⏳ Receiving the track…", "⏳ Приймаю трек…"),
    'edit_got': ("✅ <b>Трек получил!</b>\n🎵 {performer} — {title}\n\nЖми кнопки под треком: ✏️ Название, 👤 Автор или 🖼 Обложка.",
                 "✅ <b>Got the track!</b>\n🎵 {performer} — {title}\n\nUse the buttons under the track: ✏️ Title, 👤 Artist or 🖼 Cover.",
                 "✅ <b>Трек отримав!</b>\n🎵 {performer} — {title}\n\nНатискай кнопки під треком: ✏️ Назва, 👤 Автор або 🖼 Обкладинка."),
    'edit_intake_fail': ("😔 Не получилось принять файл. Попробуй ещё раз или отправь другой.",
                         "😔 Couldn't accept the file. Try again or send another one.",
                         "😔 Не вдалося прийняти файл. Спробуй ще раз або надішли інший."),
    'ed_cover_wait': ("⏳ Меняю обложку…", "⏳ Changing the cover…", "⏳ Змінюю обкладинку…"),
    'ed_cover_done': ("✅ Готово! Обложка обновлена.", "✅ Done! The cover is updated.", "✅ Готово! Обкладинку оновлено."),
    'ed_cover_fail': ("😔 Не удалось поменять обложку. Файлы больше 20 МБ изменить нельзя.",
                      "😔 Couldn't change the cover. Files over 20 MB can't be edited.",
                      "😔 Не вдалося змінити обкладинку. Файли понад 20 МБ змінити не можна."),
    'doc_bad': ("📎 Поддерживаются mp3 и m4a. Отправь подходящий файл или нажми /cancel.",
                "📎 Only mp3 and m4a are supported. Send a suitable file or tap /cancel.",
                "📎 Підтримуються mp3 і m4a. Надішли підходящий файл або натисни /cancel."),
    'friend': ("друг", "friend", "друже"),
}

TEXTS = {code: {key: values[i] for key, values in _T.items()} for i, code in enumerate(LANG_ORDER)}

MENU_KEYS = ('m_search', 'm_shazam', 'm_edit', 'm_playlists', 'm_suggest', 'm_profile', 'm_top', 'm_help')
# любая кнопка меню на любом языке -> действие
MENU_LOOKUP = {TEXTS[code][key]: key for code in LANG_ORDER for key in MENU_KEYS}


def tl(lang, key, **kw):
    """Текст по ключу на нужном языке (если перевода нет, берём русский)."""
    text = TEXTS.get(lang, TEXTS[DEFAULT_LANG]).get(key) or TEXTS[DEFAULT_LANG][key]
    return text.format(**kw) if kw else text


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


def now_str():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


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
def get_main_menu(user_id=None):
    lang = get_lang(user_id) if user_id else DEFAULT_LANG
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(types.KeyboardButton(tl(lang, 'm_search')), types.KeyboardButton(tl(lang, 'm_shazam')))
    markup.add(types.KeyboardButton(tl(lang, 'm_playlists')), types.KeyboardButton(tl(lang, 'm_suggest')))
    markup.add(types.KeyboardButton(tl(lang, 'm_edit')))
    markup.add(types.KeyboardButton(tl(lang, 'm_profile')), types.KeyboardButton(tl(lang, 'm_top')))
    markup.add(types.KeyboardButton(tl(lang, 'm_help')))
    return markup


def get_track_edit_menu(user_id, msg_id, group=False):
    lang = get_lang(user_id)
    markup = types.InlineKeyboardMarkup(row_width=3)
    markup.add(
        types.InlineKeyboardButton(tl(lang, 'b_title'), callback_data=f"ed_title_{user_id}_{msg_id}"),
        types.InlineKeyboardButton(tl(lang, 'b_artist'), callback_data=f"ed_artist_{user_id}_{msg_id}"),
        types.InlineKeyboardButton(tl(lang, 'b_cover'), callback_data=f"ed_cover_{user_id}_{msg_id}"),
    )
    markup.add(
        types.InlineKeyboardButton(tl(lang, 'b_lyrics'), callback_data=f"lyrics_{user_id}_{msg_id}"),
        types.InlineKeyboardButton(tl(lang, 'b_fav'), callback_data=f"fav_track_{user_id}_{msg_id}"),
    )
    markup.add(
        types.InlineKeyboardButton(tl(lang, 'b_playlist'), callback_data=f"pladd_{user_id}_{msg_id}"),
        types.InlineKeyboardButton(tl(lang, 'b_about'), callback_data=f"about_{user_id}_{msg_id}"),
    )
    if group:
        markup.add(types.InlineKeyboardButton(tl(lang, 'b_group_playlist'), callback_data=f"gpladd_{user_id}_{msg_id}"))
    markup.add(types.InlineKeyboardButton(tl(lang, 'b_back'), callback_data=f"back_search_{user_id}"))
    return markup


NUMBER_EMOJI = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣"]


def generate_search_message(user_id):
    search = user_search_cache.get(user_id)
    if not search:
        return None, None
    lang = get_lang(user_id)
    markup = types.InlineKeyboardMarkup(row_width=5)
    text = tl(lang, 'found_hdr', q=h(short(search['query'], 50))) + "\n\n"
    buttons = []
    for i, entry in enumerate(search['entries']):
        text += (f"{NUMBER_EMOJI[i]} <b>{h(short(entry['title']))}</b>\n"
                 f"      👤 {h(short(entry['uploader'], 40))} · ⏱ {format_duration(entry['duration'])}\n\n")
        buttons.append(types.InlineKeyboardButton(f"⬇️ {i + 1}", callback_data=f"dl_{search['id']}_{i}_{user_id}"))
    text += tl(lang, 'tap_number')
    markup.row(*buttons)
    markup.add(types.InlineKeyboardButton(tl(lang, 'close'), callback_data="back_to_menu"))
    return text, markup


def profile_view(user_id):
    lang = get_lang(user_id)
    achieved = db("SELECT COUNT(*) FROM achievements WHERE user_id = ?", (user_id,), "one")[0]
    text = tl(lang, 'profile', uid=user_id, since=h(get_join_date(user_id)), tracks=get_stats(user_id),
              favs=len(get_favorites(user_id)), pls=len(user_playlists(user_id)),
              ach=achieved, ach_total=len(ACHIEVEMENTS), streak=streaks(user_id)[0])
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(types.InlineKeyboardButton(tl(lang, 'p_history'), callback_data="history"),
               types.InlineKeyboardButton(tl(lang, 'p_favs'), callback_data="show_favorites"))
    markup.add(types.InlineKeyboardButton(tl(lang, 'm_playlists'), callback_data="pl_list"),
               types.InlineKeyboardButton(tl(lang, 'p_ach'), callback_data="ach"))
    markup.add(types.InlineKeyboardButton(tl(lang, 'p_subs'), callback_data="subs"),
               types.InlineKeyboardButton(tl(lang, 'p_lang'), callback_data="lang_menu"))
    return text, markup


def back_to_profile_markup(extra=None, user_id=None):
    lang = get_lang(user_id) if user_id else DEFAULT_LANG
    markup = types.InlineKeyboardMarkup(row_width=2)
    row = ([extra] if extra else []) + [types.InlineKeyboardButton(tl(lang, 'back'), callback_data="profile_back")]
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
        return None, 'lyr_none'
    report_error("Тексты песен", RuntimeError("Ни один сервис текстов не ответил"), f"🎵 {artist} — {title}")
    return None, 'lyr_down'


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
        was_blocked = yt_is_blocked()
        yt_blocked_until = time.time() + 600
        if not was_blocked:
            report_error("YouTube", RuntimeError("YouTube просит войти или ограничил IP хостинга. "
                                                 "10 минут работаю через SoundCloud. Если повторяется, обнови cookies.txt"))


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
    """Источники: yt (YouTube), ytm (YouTube Music, там чаще точные студийные версии), sc (SoundCloud)."""
    opts = {**ydl_base(), 'extract_flat': True, 'socket_timeout': 12}
    if source == 'ytm':
        target = "https://music.youtube.com/search?q=" + quote(query)
        opts['playlistend'] = 6
    else:
        target = f"{'ytsearch6' if source == 'yt' else 'scsearch6'}:{query}"
    with yt_dlp.YoutubeDL(opts) as ydl:
        result = ydl.extract_info(target, download=False)
    source = 'yt' if source == 'ytm' else source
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
    order = ('sc', 'yt') if yt_is_blocked() else ('yt', 'ytm', 'sc')
    entries = []
    errors = []
    for source in order:
        try:
            entries = flat_search(source, query)
        except Exception as e:
            print(f"[ПОИСК {source}] {e}")
            errors.append(f"{source}: {e}")
            mark_yt_blocked(e)
        if entries:
            break
    if not entries and len(errors) == len(order):
        raise RuntimeError("Все источники поиска не отвечают: " + " | ".join(errors)[:300])
    if entries:
        if len(search_ttl_cache) > 200:
            search_ttl_cache.clear()
        search_ttl_cache[key] = (time.time(), entries)
    return entries


def search_music(message, query, search_type="Текст", status_msg=None, user=None):
    chat_id = message.chat.id
    user = user or message.from_user
    lang = get_lang(user.id)
    bot.send_chat_action(chat_id, 'typing')
    text = tl(lang, 'searching', q=h(short(query, 120)))
    if status_msg:
        safe_edit(text, chat_id, status_msg.message_id)
        msg = status_msg
    else:
        msg = bot.reply_to(message, text, parse_mode='HTML')
    write_log(user.username, user.id, search_type, query)
    try:
        save_search(user.id, query)
    except Exception as e:
        print(f"[ЖУРНАЛ ПОИСКА] {e}")

    try:
        entries = search_tracks(query.replace('-', ' ').strip())
    except Exception as e:
        print(f"[ОШИБКА ПОИСКА] {e}")
        report_error("Поиск треков", e, user_ctx(user, f"Запрос: {query}"))
        safe_edit(tl(lang, 'search_error'), chat_id, msg.message_id)
        return
    if not entries:
        safe_edit(tl(lang, 'not_found'), chat_id, msg.message_id)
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
                                      reply_markup=get_track_edit_menu(user_id, sent.message_id, group=chat_id < 0))
    except Exception as e:
        print(f"[КНОПКИ] {e}")
    return data


def apply_track_edit(chat_id, user_id, msg_id, title=None, performer=None, cover_bytes=None):
    """Telegram не меняет теги при отправке по file_id, поэтому файл загружается заново."""
    data = get_track(user_id, msg_id)
    if not data:
        raise UserError(tr(user_id, 'expired_track'))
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
def make_progress_hook(chat_id, message_id, header, inline_id=None, lang=DEFAULT_LANG):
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
                push(tl(lang, 'downloading', header=header, bar=progress_bar(percent), pct=percent))
            elif d.get('status') == 'finished' and state['stage'] == 'download':
                state['stage'] = 'convert'
                push(tl(lang, 'processing', header=header, bar=progress_bar(100)))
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
    if entry['source'] != 'yt' and not yt_is_blocked():
        targets.append(('yt', f"ytsearch1:{performer} {title} audio"))   # если SoundCloud не отдал, ищем на YouTube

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
    lang = get_lang(user_id)
    with busy_lock:
        if user_id in busy:
            bot.send_message(chat_id, tl(lang, 'busy'))
            return
        busy.add(user_id)

    work_dir = None
    got_slot = False
    try:
        if entry.get('duration') and entry['duration'] > MAX_DURATION_SEC:
            safe_edit(tl(lang, 'too_long', mins=MAX_DURATION_SEC // 60), chat_id, status_id)
            return

        title, performer = clean_metadata(entry['title'], entry['uploader'])
        header = f"🎵 <b>{h(performer)} — {h(title)}</b>"

        # 1) Уже скачивали этот трек: отправляем по file_id мгновенно
        cached = get_cached_track(entry['key'])
        if cached:
            safe_edit(tl(lang, 'in_cache', header=header), chat_id, status_id)
            try:
                sent = bot.send_audio(chat_id, cached[0], caption=CAPTION, timeout=60)
                finish_download(chat_id, user, status_id, sent, title, performer, entry, cached_hit=True)
                return
            except Exception as e:
                print(f"[КЭШ] не вышло, качаю заново: {e}")

        # 2) Ограничиваем число одновременных загрузок
        if not download_slots.acquire(blocking=False):
            safe_edit(tl(lang, 'queued', header=header), chat_id, status_id)
            download_slots.acquire()
        got_slot = True

        safe_edit(tl(lang, 'downloading', header=header, bar=progress_bar(0), pct=0), chat_id, status_id)
        bot.send_chat_action(chat_id, 'upload_voice')
        work_dir = make_temp_dir()
        thumb_future = pool.submit(fetch_bytes, entry.get('thumb'))  # обложка грузится параллельно

        hook = make_progress_hook(chat_id, status_id, header, lang=lang)
        info, mp3_file = download_audio(entry, work_dir, performer, title, hook)

        size_mb = os.path.getsize(mp3_file) / (1024 * 1024)
        if size_mb > MAX_FILE_SIZE_MB:
            safe_edit(tl(lang, 'too_big', mb=f"{size_mb:.0f}"), chat_id, status_id)
            return

        safe_edit(tl(lang, 'sending', header=header), chat_id, status_id)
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
        report_error("Скачивание трека", e, user_ctx(user, f"🎵 {entry.get('title', '')}\n🔗 {entry.get('url', '')}"))
        safe_edit(tl(lang, 'dl_failed'), chat_id, status_id)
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
    try:
        if datetime.datetime.now().hour < 5:
            bump(user.id, 'night')
        check_achievements(user.id, chat_id)
    except Exception as e:
        print(f"[ДОСТИЖЕНИЯ] {e}")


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
    check_achievements(user.id, user.id)


def run_inline_download(user, inline_id, entry):
    got_slot = False
    work_dir = None
    storage_msg = None
    title, performer = clean_metadata(entry['title'], entry['uploader'])
    header = f"🎵 <b>{h(performer)} — {h(title)}</b>"
    markup = inline_loading_markup()
    lang = get_lang(user.id)
    try:
        if entry.get('duration') and entry['duration'] > MAX_DURATION_SEC:
            safe_edit_inline(tl(lang, 'too_long', mins=MAX_DURATION_SEC // 60), inline_id)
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
            safe_edit_inline(tl(lang, 'queued', header=header), inline_id, markup)
            download_slots.acquire()
        got_slot = True

        safe_edit_inline(tl(lang, 'downloading', header=header, bar=progress_bar(0), pct=0), inline_id, markup)
        work_dir = make_temp_dir()
        thumb_future = pool.submit(fetch_bytes, entry.get('thumb'))

        hook = make_progress_hook(None, None, header, inline_id=inline_id, lang=lang)
        info, mp3_file = download_audio(entry, work_dir, performer, title, hook)

        size_mb = os.path.getsize(mp3_file) / (1024 * 1024)
        if size_mb > MAX_FILE_SIZE_MB:
            safe_edit_inline(tl(lang, 'too_big', mb=f"{size_mb:.0f}"), inline_id)
            return

        safe_edit_inline(tl(lang, 'sending', header=header), inline_id, markup)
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
        report_error("Инлайн-загрузка трека", e, user_ctx(user, f"🎵 {entry.get('title', '')}"))
        safe_edit_inline(tl(lang, 'dl_failed') + f"\n\n👉 {BOT_USERNAME}", inline_id)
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


def entry_from_link(url, lang=DEFAULT_LANG):
    host = (urlparse(url).hostname or '').lower()
    if host.startswith('www.'):
        host = host[4:]
    is_yt = host in YT_HOSTS
    is_sc = host in SC_HOSTS
    if not (is_yt or is_sc):
        raise UserError(tl(lang, 'link_bad'))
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
            raise UserError(tl(lang, 'link_live'))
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
    raise UserError(tl(lang, 'link_unreadable'))


def handle_link(message, url):
    user = message.from_user
    lang = get_lang(user.id)
    status = bot.reply_to(message, tl(lang, 'reading_link'), parse_mode='HTML')
    write_log(user.username, user.id, "Ссылка", url)
    try:
        entry = entry_from_link(url, lang)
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
    lang = get_lang(message.from_user.id)
    msg = bot.reply_to(message, tl(lang, 'sh_listening'), parse_mode='HTML')
    sample = file_path
    try:
        if not AUDD_API_TOKEN:
            safe_edit(tl(lang, 'sh_unavailable'), chat_id, msg.message_id)
            return
        sample = trim_audio(file_path)
        with open(sample, 'rb') as f:
            response = requests.post('https://api.audd.io/', data={'api_token': AUDD_API_TOKEN},
                                     files={'file': f}, timeout=30).json()

        result = response.get('result') if response.get('status') == 'success' else None
        if result and result.get('artist') and result.get('title'):
            artist, title = result['artist'], result['title']
            safe_edit(tl(lang, 'sh_found', artist=h(artist), title=h(title)), chat_id, msg.message_id)
            write_log(message.from_user.username, message.from_user.id, "Shazam", f"{artist} {title}")
            bump(message.from_user.id, 'shazam')
            search_music(message, f"{artist} {title}", search_type="Shazam", status_msg=msg)
            return

        if response.get('status') == 'error':
            print(f"[SHAZAM] {response.get('error')}")
        safe_edit(tl(lang, 'sh_not_found'), chat_id, msg.message_id)
    except Exception as e:
        print(f"[ОШИБКА SHAZAM] {e}")
        report_error("Shazam (распознавание)", e, user_ctx(message.from_user))
        safe_edit(tl(lang, 'sh_error'), chat_id, msg.message_id)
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
# =====================================================================
#  ОШИБКИ -> СООБЩЕНИЕ АДМИНУ В БОТА
# =====================================================================
err_lock = threading.Lock()
_err_seen = {}      # ключ ошибки -> [время последней отправки, сколько раз повторилась молча]
IGNORED_ERRORS = ("message is not modified", "bot was blocked", "query is too old", "message to edit not found",
                  "message can't be deleted", "user is deactivated", "chat not found", "message to delete not found",
                  "not enough rights", "have no rights", "was kicked", "bot can't initiate")


def report_error(where, exc, ctx=""):
    """Присылает админу описание ошибки. Одинаковые ошибки не чаще раза в 10 минут."""
    try:
        text = str(exc)
        if not NOTIFY_ADMIN_ERRORS or any(part in text for part in IGNORED_ERRORS):
            return
        key = f"{where}|{type(exc).__name__}|{text[:100]}"
        now = time.time()
        with err_lock:
            record = _err_seen.get(key)
            if record and now - record[0] < 600:
                record[1] += 1
                return
            repeats = record[1] if record else 0
            _err_seen[key] = [now, 0]
            if len(_err_seen) > 200:
                for old in sorted(_err_seen, key=lambda k: _err_seen[k][0])[:100]:
                    _err_seen.pop(old, None)
        tb = ""
        if getattr(exc, '__traceback__', None):
            tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))[-700:]
        body = f"{type(exc).__name__}: {text[:400]}"
        message = (f"🚨 <b>Ошибка бота</b> (v{VERSION})\n📍 {h(where)}\n"
                   + (f"{h(ctx)}\n" if ctx else "")
                   + f"<pre>{h(body)}</pre>"
                   + (f"\n<pre>{h(tb)}</pre>" if tb else "")
                   + (f"\n🔁 Такая же ошибка была ещё {repeats} раз за это время" if repeats else ""))
        bot.send_message(ADMIN_ID, message[:4000], parse_mode='HTML')
    except Exception as e:
        print(f"[REPORT_ERROR] {e}")


class AdminExceptionHandler:
    """Ловит всё, что не поймали обработчики, и сообщает админу."""
    def handle(self, exception):
        print(f"[НЕОБРАБОТАННАЯ ОШИБКА] {exception}", flush=True)
        report_error("Необработанная ошибка в обработчике", exception)
        return True


def user_ctx(user, extra=""):
    if user is None:
        return extra
    name = f"@{user.username}" if getattr(user, 'username', None) else f"id {user.id}"
    return f"👤 {name} ({user.id})" + (f"\n{extra}" if extra else "")


# =====================================================================
#  ВНЕШНИЕ ДАННЫЕ ОБ ИСПОЛНИТЕЛЯХ (Deezer, без ключа)
# =====================================================================
HTTP_HEADERS = {'User-Agent': 'MusicTelegramBot/1.3'}
api_cache = {}       # ключ -> (время, значение)


def cached_call(key, ttl, fn):
    item = api_cache.get(key)
    if item and time.time() - item[0] < ttl:
        return item[1]
    value = fn()
    if len(api_cache) > 600:
        api_cache.clear()
    api_cache[key] = (time.time(), value)
    return value


def deezer(path, **params):
    r = requests.get("https://api.deezer.com" + path, params=params, headers=HTTP_HEADERS, timeout=8)
    r.raise_for_status()
    data = r.json()
    if isinstance(data, dict) and data.get('error'):
        raise RuntimeError(f"Deezer: {data['error']}")
    return data


def first_artist(name):
    """Из «A, B feat. C» берём первого исполнителя."""
    parts = re.split(r',|&|\sи\s|\sx\s|\sfeat\.?\s|\sft\.?\s', _clean_for_lyrics(name), flags=re.IGNORECASE)
    return parts[0].strip()


def find_artist(name):
    name = first_artist(name)
    if not name:
        return None

    def load():
        items = deezer('/search/artist', q=name, limit=5).get('data') or []
        want = _norm(name)
        for item in items:
            if _norm(item.get('name')) == want:
                return item
        return items[0] if items else None
    return cached_call(('artist', _norm(name)), 3600, load)


def artist_by_id(artist_id):
    return cached_call(('artist_id', artist_id), 3600, lambda: deezer(f'/artist/{artist_id}'))


def artist_top(artist_id, limit=10):
    return cached_call(('top', artist_id, limit), 3600,
                       lambda: deezer(f'/artist/{artist_id}/top', limit=limit).get('data') or [])


def artist_related(artist_id, limit=8):
    return cached_call(('related', artist_id, limit), 6 * 3600,
                       lambda: deezer(f'/artist/{artist_id}/related', limit=limit).get('data') or [])


def artist_albums(artist_id):
    return deezer(f'/artist/{artist_id}/albums', limit=50).get('data') or []


def album_tracks(album_id):
    return cached_call(('album', album_id), 6 * 3600,
                       lambda: deezer(f'/album/{album_id}/tracks', limit=30).get('data') or [])


def artist_of_query(query):
    """Свободный запрос («metallica sandman») -> исполнитель по первому найденному треку."""
    def load():
        items = deezer('/search', q=query, limit=1).get('data') or []
        return items[0].get('artist') if items else None
    return cached_call(('qartist', query.lower()), 6 * 3600, load)


def format_num(value):
    try:
        return f"{int(value):,}".replace(",", " ")
    except Exception:
        return "—"


# ---------- списки «нажми на номер -> поиск трека» ----------
pick_cache = OrderedDict()      # (user_id, token) -> {'items': [(подпись, запрос)], 'ts'}
pick_counter = itertools.count(1)


def make_pick(user_id, items):
    token = next(pick_counter)
    pick_cache[(user_id, token)] = {'items': items, 'ts': time.time()}
    while len(pick_cache) > 500:
        pick_cache.popitem(last=False)
    return token


def pick_rows(user_id, token, count):
    """Кнопки ⬇️ 1…N, по пять в ряд."""
    buttons = [types.InlineKeyboardButton(f"⬇️ {i + 1}", callback_data=f"pk_{token}_{i}") for i in range(count)]
    return [buttons[i:i + 5] for i in range(0, len(buttons), 5)]


# =====================================================================
#  КАРТОЧКА ИСПОЛНИТЕЛЯ И ПОДПИСКИ НА НОВИНКИ
# =====================================================================
def is_subscribed(user_id, artist_id):
    return db("SELECT 1 FROM subscriptions WHERE user_id = ? AND artist_id = ?", (user_id, artist_id), "one") is not None


def sub_button(lang, user_id, artist_id):
    key = 'ar_unsub' if is_subscribed(user_id, artist_id) else 'ar_sub'
    return types.InlineKeyboardButton(tl(lang, key), callback_data=f"sub_{artist_id}")


def show_artist(chat_id, user, name):
    lang = get_lang(user.id)
    try:
        artist = find_artist(name)
        if not artist:
            bot.send_message(chat_id, tl(lang, 'ar_not_found'))
            return
        tracks = artist_top(artist['id'], 10)[:8]
        details = artist_by_id(artist['id'])
    except Exception as e:
        print(f"[АРТИСТ] {e}")
        report_error("Информация об исполнителе (Deezer)", e, user_ctx(user, f"Запрос: {name}"))
        bot.send_message(chat_id, tl(lang, 'ar_unavailable'))
        return
    items = [(f"{t.get('artist', {}).get('name', artist['name'])} — {t.get('title', '')}",
              f"{t.get('artist', {}).get('name', artist['name'])} {t.get('title', '')}") for t in tracks]
    lines = "\n".join(f"{i + 1}. {h(short(t.get('title', ''), 45))}" for i, t in enumerate(tracks)) or "—"
    text = tl(lang, 'ar_card', name=h(artist['name']), fans=format_num(details.get('nb_fan')),
              albums=format_num(details.get('nb_album')), tracks=lines)
    markup = types.InlineKeyboardMarkup()
    if items:
        for row in pick_rows(user.id, make_pick(user.id, items), len(items)):
            markup.row(*row)
    markup.add(sub_button(lang, user.id, artist['id']))
    photo = artist.get('picture_xl') or artist.get('picture_big')
    if photo:
        try:
            bot.send_photo(chat_id, photo, caption=text, parse_mode='HTML', reply_markup=markup)
            return
        except Exception as e:
            print(f"[АРТИСТ ФОТО] {e}")
    bot.send_message(chat_id, text, parse_mode='HTML', reply_markup=markup)


def toggle_subscription(call, artist_id):
    user_id, chat_id = call.from_user.id, call.message.chat.id
    lang = get_lang(user_id)
    try:
        name = artist_by_id(artist_id).get('name') or str(artist_id)
    except Exception as e:
        report_error("Подписка на исполнителя (Deezer)", e, user_ctx(call.from_user))
        bot.send_message(chat_id, tl(lang, 'ar_unavailable'))
        return
    if is_subscribed(user_id, artist_id):
        db("DELETE FROM subscriptions WHERE user_id = ? AND artist_id = ?", (user_id, artist_id))
        bot.send_message(chat_id, tl(lang, 'ar_unsubscribed', name=h(name)), parse_mode='HTML')
    else:
        db("INSERT OR IGNORE INTO subscriptions (user_id, artist_id, name, since) VALUES (?, ?, ?, ?)",
           (user_id, artist_id, name, datetime.datetime.now().strftime("%Y-%m-%d")))
        bot.send_message(chat_id, tl(lang, 'ar_subscribed', name=h(name)), parse_mode='HTML')
    # обновляем только кнопку подписки, остальные оставляем
    try:
        old = call.message.reply_markup.keyboard if call.message.reply_markup else []
        markup = types.InlineKeyboardMarkup()
        for row in old:
            kept = [b for b in row if not (b.callback_data or "").startswith("sub_")]
            if kept:
                markup.row(*kept)
        markup.add(sub_button(lang, user_id, artist_id))
        bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=markup)
    except Exception as e:
        print(f"[ПОДПИСКА КНОПКА] {e}")


def subs_view(user_id):
    lang = get_lang(user_id)
    rows = db("SELECT artist_id, name FROM subscriptions WHERE user_id = ? ORDER BY rowid DESC LIMIT 30", (user_id,), "all")
    markup = types.InlineKeyboardMarkup(row_width=1)
    for artist_id, name in rows:
        markup.add(types.InlineKeyboardButton(f"🔕 {short(name, 40)}", callback_data=f"unsub_{artist_id}"))
    markup.add(types.InlineKeyboardButton(tl(lang, 'back'), callback_data="profile_back"))
    return (tl(lang, 'sub_title') if rows else tl(lang, 'sub_empty')), markup


def check_new_releases():
    subs = db("SELECT user_id, artist_id, name, since FROM subscriptions", fetch="all")
    by_artist = {}
    for user_id, artist_id, name, since in subs:
        by_artist.setdefault(artist_id, []).append((user_id, name, since))
    today = datetime.date.today()
    oldest = (today - datetime.timedelta(days=45)).isoformat()
    for artist_id, followers in by_artist.items():
        try:
            albums = artist_albums(artist_id)
        except Exception as e:
            print(f"[НОВИНКИ] {artist_id}: {e}")
            report_error("Проверка новинок (Deezer)", e)
            continue
        time.sleep(0.4)
        for album in albums:
            released = album.get('release_date') or ""
            if not released or released < oldest or released > today.isoformat():
                continue
            for user_id, name, since in followers:
                if released < since:
                    continue
                if db("SELECT 1 FROM seen_releases WHERE user_id = ? AND album_id = ?", (user_id, album['id']), "one"):
                    continue
                db("INSERT OR IGNORE INTO seen_releases (user_id, album_id) VALUES (?, ?)", (user_id, album['id']))
                try:
                    send_release(user_id, name, album)
                except Exception as e:
                    print(f"[НОВИНКИ ОТПРАВКА] {user_id}: {e}")
                    if "blocked" in str(e) or "deactivated" in str(e):
                        db("DELETE FROM subscriptions WHERE user_id = ?", (user_id,))
                time.sleep(0.2)


def send_release(user_id, artist_name, album):
    lang = get_lang(user_id)
    tracks = []
    try:
        tracks = album_tracks(album['id'])[:10]
    except Exception as e:
        print(f"[НОВИНКИ ТРЕКИ] {e}")
    items = [(t.get('title', ''), f"{artist_name} {t.get('title', '')}") for t in tracks]
    if not items:
        items = [(album.get('title', ''), f"{artist_name} {album.get('title', '')}")]
    lines = "\n".join(f"{i + 1}. {h(short(label, 45))}" for i, (label, _) in enumerate(items))
    text = tl(lang, 'rel_msg', artist=h(artist_name), title=h(album.get('title', '')),
              date=h(album.get('release_date', '')), tracks=lines)
    markup = types.InlineKeyboardMarkup()
    for row in pick_rows(user_id, make_pick(user_id, items), len(items)):
        markup.row(*row)
    cover = album.get('cover_xl') or album.get('cover_big')
    if cover:
        try:
            bot.send_photo(user_id, cover, caption=text, parse_mode='HTML', reply_markup=markup)
            return
        except Exception as e:
            print(f"[НОВИНКИ ФОТО] {e}")
    bot.send_message(user_id, text, parse_mode='HTML', reply_markup=markup)


def release_watcher():
    time.sleep(180)
    while True:
        try:
            check_new_releases()
        except Exception as e:
            print(f"[НОВИНКИ] {e}")
            report_error("Проверка новинок", e)
        time.sleep(RELEASE_CHECK_EVERY)


# =====================================================================
#  ПРЕДЛОЖЕНИЯ «ЧТО ПОСЛУШАТЬ»
# =====================================================================
def history_artist_counts(user_id):
    counts, names = Counter(), {}
    rows = [(r[0], 1) for r in db("SELECT query FROM history WHERE user_id = ? ORDER BY id DESC LIMIT 150", (user_id,), "all")]
    rows += [(r[0], 2) for r in db("SELECT query FROM favorites WHERE user_id = ? ORDER BY id DESC LIMIT 50", (user_id,), "all")]
    for query, weight in rows:
        if query and " - " in query:
            artist = first_artist(query.split(" - ", 1)[0])
            if artist and artist.lower() != "unknown":
                counts[artist.lower()] += weight
                names.setdefault(artist.lower(), artist)
    return counts, names


def build_suggestions(user_id, shuffle=False):
    """[(подпись, запрос)]: треки похожих исполнителей, которых человек ещё не скачивал."""
    counts, names = history_artist_counts(user_id)
    seeds = {}
    for key, _ in counts.most_common(3):
        try:
            artist = find_artist(names[key])
        except Exception as e:
            print(f"[ПОДБОРКА] {e}")
            continue
        if artist:
            seeds[artist['id']] = artist['name']
    if len(seeds) < 3:
        recent = db("SELECT query FROM search_log WHERE user_id = ? GROUP BY query ORDER BY MAX(id) DESC LIMIT 4",
                    (user_id,), "all")
        for (query,) in recent:
            if len(seeds) >= 3:
                break
            try:
                artist = artist_of_query(query)
            except Exception as e:
                print(f"[ПОДБОРКА ПОИСК] {e}")
                continue
            if artist and artist.get('id'):
                seeds.setdefault(artist['id'], artist.get('name', ''))
    if not seeds:
        return []

    known = {_norm(r[0]) for r in db("SELECT query FROM history WHERE user_id = ? ORDER BY id DESC LIMIT 400", (user_id,), "all") if r[0]}
    wanted_ids = []
    for artist_id in seeds:
        try:
            related = list(artist_related(artist_id, 8))
        except Exception as e:
            print(f"[ПОДБОРКА ПОХОЖИЕ] {e}")
            related = []
        if shuffle:
            random.shuffle(related)
        wanted_ids += [r['id'] for r in related[:2] if r.get('id')]
    wanted_ids += list(seeds)

    def fetch(artist_id):
        try:
            return artist_top(artist_id, 6)
        except Exception as e:
            print(f"[ПОДБОРКА ТОП] {e}")
            return []

    results = list(pool.map(fetch, wanted_ids))
    items, seen = [], set()
    for tracks in results:
        if shuffle:
            random.shuffle(tracks)
        added = 0
        for track in tracks:
            artist = (track.get('artist') or {}).get('name', '')
            title = track.get('title', '')
            norm = _norm(f"{artist} - {title}")
            if not artist or not title or norm in known or norm in seen:
                continue
            seen.add(norm)
            items.append((f"{artist} — {title}", f"{artist} {title}"))
            added += 1
            if added >= 2:
                break
    if shuffle:
        random.shuffle(items)
    return items[:10]


def send_suggestions(chat_id, user, edit_id=None, shuffle=False):
    lang = get_lang(user.id)
    if edit_id:
        status_id = edit_id
        safe_edit(tl(lang, 'sg_wait'), chat_id, status_id)
    else:
        status_id = bot.send_message(chat_id, tl(lang, 'sg_wait')).message_id
    popular = False
    try:
        items = build_suggestions(user.id, shuffle=shuffle)
    except Exception as e:
        print(f"[ПОДБОРКА] {e}")
        report_error("Предложения «что послушать»", e, user_ctx(user))
        items = []
    if not items:
        top = get_global_top()
        items = [(short(row[0], 60), row[0].replace(" - ", " ")) for row in top if row[0]]
        popular = True
    if not items:
        safe_edit(tl(lang, 'sg_fail'), chat_id, status_id)
        return
    lines = "\n".join(f"{i + 1}. {h(short(label, 60))}" for i, (label, _) in enumerate(items))
    text = tl(lang, 'sg_popular' if popular else 'sg_title', items=lines)
    markup = types.InlineKeyboardMarkup()
    for row in pick_rows(user.id, make_pick(user.id, items), len(items)):
        markup.row(*row)
    if not popular:
        markup.add(types.InlineKeyboardButton(tl(lang, 'sg_refresh'), callback_data="sg_refresh"))
    safe_edit(text, chat_id, status_id, markup)


# =====================================================================
#  ПЛЕЙЛИСТЫ (личные и общий плейлист группы)
# =====================================================================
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


def is_chat_admin(chat_id, user_id):
    if user_id == ADMIN_ID:
        return True
    try:
        return bot.get_chat_member(chat_id, user_id).status in ('administrator', 'creator')
    except Exception:
        return False


def pl_can_view(user_id, chat_id, pl):
    if pl['chat_id'] is None:
        return user_id == pl['owner_id']
    return chat_id == pl['chat_id']


def pl_can_remove(user_id, chat_id, pl, added_by):
    if pl['chat_id'] is None:
        return user_id == pl['owner_id']
    return user_id == added_by or is_chat_admin(chat_id, user_id)


def playlists_view(user_id):
    lang = get_lang(user_id)
    rows = user_playlists(user_id)
    text = tl(lang, 'pl_title') + ("" if rows else "\n\n" + tl(lang, 'pl_empty'))
    markup = types.InlineKeyboardMarkup(row_width=1)
    for pid, name, count in rows:
        markup.add(types.InlineKeyboardButton(f"🎼 {short(name, 30)} ({count})", callback_data=f"pl_open_{pid}_0"))
    markup.add(types.InlineKeyboardButton(tl(lang, 'pl_new'), callback_data="pl_new"))
    return text, markup


def playlist_view(user_id, pid, page=0):
    lang = get_lang(user_id)
    pl = pl_row(pid)
    if not pl:
        return tl(lang, 'pl_gone'), None
    tracks = playlist_tracks(pid)
    group = pl['chat_id'] is not None
    pages = max(1, (len(tracks) + PLAYLIST_PAGE - 1) // PLAYLIST_PAGE)
    page = max(0, min(page, pages - 1))
    chunk = tracks[page * PLAYLIST_PAGE:(page + 1) * PLAYLIST_PAGE]
    head = tl(lang, 'gpl_title', n=len(tracks)) if group else tl(lang, 'pl_view_hdr', name=h(pl['name']), n=len(tracks))
    if chunk:
        body = "\n".join(f"{page * PLAYLIST_PAGE + i + 1}. {h(short(f'{t[3]} — {t[2]}', 60))}" for i, t in enumerate(chunk))
    else:
        body = tl(lang, 'gpl_empty' if group else 'pl_view_empty')
    markup = types.InlineKeyboardMarkup()
    for i, t in enumerate(chunk):
        markup.row(types.InlineKeyboardButton(f"▶️ {page * PLAYLIST_PAGE + i + 1}. {short(f'{t[3]} — {t[2]}', 26)}",
                                              callback_data=f"pl_play_{pid}_{t[0]}"),
                   types.InlineKeyboardButton("❌", callback_data=f"pl_rm_{pid}_{t[0]}"))
    if pages > 1:
        nav = []
        if page > 0:
            nav.append(types.InlineKeyboardButton("◀️", callback_data=f"pl_open_{pid}_{page - 1}"))
        nav.append(types.InlineKeyboardButton(f"{page + 1}/{pages}", callback_data="noop"))
        if page < pages - 1:
            nav.append(types.InlineKeyboardButton("▶️", callback_data=f"pl_open_{pid}_{page + 1}"))
        markup.row(*nav)
    if tracks:
        markup.add(types.InlineKeyboardButton(tl(lang, 'pl_send_all'), callback_data=f"pl_all_{pid}"))
    if not group:
        markup.add(types.InlineKeyboardButton(tl(lang, 'pl_delete'), callback_data=f"pl_delask_{pid}"))
        markup.add(types.InlineKeyboardButton(tl(lang, 'pl_to_list'), callback_data="pl_list"))
    return f"{head}\n\n{body}", markup


def add_track_result_text(lang, result, name, count=MAX_PLAYLIST_TRACKS):
    if result == 'ok':
        return tl(lang, 'pl_added', name=h(name))
    if result == 'dup':
        return tl(lang, 'pl_dup', name=h(name))
    return tl(lang, 'pl_full', n=count)


def create_and_add(chat_id, user_id, name, track):
    """Создаёт плейлист, при необходимости сразу кладёт в него трек."""
    lang = get_lang(user_id)
    pid = create_playlist(user_id, name)
    if pid is None:
        bot.send_message(chat_id, tl(lang, 'pl_limit', n=MAX_PLAYLISTS))
        return None
    bot.send_message(chat_id, tl(lang, 'pl_created', name=h(name[:40])), parse_mode='HTML')
    if track:
        result = add_track_to_playlist(pid, track['file_id'], track['title'], track['performer'], user_id)
        bot.send_message(chat_id, add_track_result_text(lang, result, name[:40]), parse_mode='HTML')
    check_achievements(user_id, chat_id)
    return pid


def send_playlist_tracks(chat_id, user, pid, limit=10):
    for _, file_id, title, performer, _ in playlist_tracks(pid)[:limit]:
        try:
            sent = bot.send_audio(chat_id, file_id, caption=CAPTION, timeout=60)
            register_track(chat_id, user.id, sent, title, performer)
        except Exception as e:
            print(f"[ПЛЕЙЛИСТ ОТПРАВКА] {e}")
        time.sleep(0.5)


# =====================================================================
#  ДОСТИЖЕНИЯ
# =====================================================================
ACHIEVEMENTS = [
    ('first', '🎧', 'tracks', 1), ('t10', '🎶', 'tracks', 10), ('t50', '💿', 'tracks', 50),
    ('t100', '💯', 'tracks', 100), ('t500', '👑', 'tracks', 500),
    ('streak3', '🔥', 'streak', 3), ('streak7', '📅', 'streak', 7), ('streak30', '🏅', 'streak', 30),
    ('artists10', '🧭', 'artists', 10), ('artists30', '🌍', 'artists', 30),
    ('pl1', '🎼', 'playlists', 1), ('pltracks20', '📚', 'pltracks', 20),
    ('shazam5', '🎤', 'shazam', 5), ('lyrics10', '📜', 'lyrics', 10), ('edits3', '✏️', 'edits', 3),
    ('night', '🦉', 'night', 1),
]
METRIC_TEXT = {'tracks': 'd_tracks', 'streak': 'd_streak', 'artists': 'd_artists', 'playlists': 'd_playlists',
               'pltracks': 'd_pltracks', 'shazam': 'd_shazam', 'lyrics': 'd_lyrics', 'edits': 'd_edits', 'night': 'd_night'}


def bump(user_id, key, chat_id=None):
    """Увеличивает счётчик действия и проверяет достижения."""
    db("INSERT INTO counters (user_id, key, value) VALUES (?, ?, 1) "
       "ON CONFLICT(user_id, key) DO UPDATE SET value = value + 1", (user_id, key))
    if chat_id:
        check_achievements(user_id, chat_id)


def streaks(user_id):
    """(текущая серия дней, лучшая серия): дни, когда человек скачивал хотя бы один трек."""
    rows = db("SELECT DISTINCT substr(ts, 1, 10) FROM history WHERE user_id = ? AND ts IS NOT NULL", (user_id,), "all")
    days = set()
    for (value,) in rows:
        try:
            days.add(datetime.date.fromisoformat(value))
        except Exception:
            pass
    if not days:
        return 0, 0
    best = run = 0
    previous = None
    for day in sorted(days):
        run = run + 1 if previous and (day - previous).days == 1 else 1
        best = max(best, run)
        previous = day
    today = datetime.date.today()
    cursor = today if today in days else (today - datetime.timedelta(days=1) if (today - datetime.timedelta(days=1)) in days else None)
    current = 0
    while cursor and cursor in days:
        current += 1
        cursor -= datetime.timedelta(days=1)
    return current, best


def user_metrics(user_id):
    metrics = {'tracks': get_stats(user_id), 'streak': streaks(user_id)[0]}
    artists = set()
    for (query,) in db("SELECT query FROM history WHERE user_id = ?", (user_id,), "all"):
        if query and " - " in query:
            artists.add(first_artist(query.split(" - ", 1)[0]).lower())
    metrics['artists'] = len(artists)
    playlists = user_playlists(user_id)
    metrics['playlists'] = len(playlists)
    metrics['pltracks'] = max([p[2] for p in playlists], default=0)
    for key, value in db("SELECT key, value FROM counters WHERE user_id = ?", (user_id,), "all"):
        metrics[key] = value
    return metrics


def check_achievements(user_id, chat_id):
    """Выдаёт новые достижения и пишет об этом человеку."""
    try:
        metrics = user_metrics(user_id)
        have = {r[0] for r in db("SELECT code FROM achievements WHERE user_id = ?", (user_id,), "all")}
        fresh = [a for a in ACHIEVEMENTS if a[0] not in have and metrics.get(a[2], 0) >= a[3]]
        if not fresh:
            return
        lang = get_lang(user_id)
        for code, *_ in fresh:
            db("INSERT OR IGNORE INTO achievements (user_id, code, ts) VALUES (?, ?, ?)", (user_id, code, now_str()))
        items = "\n".join(f"{emoji} <b>{tl(lang, 'a_' + code)}</b>" for code, emoji, _, _ in fresh)
        target = chat_id if chat_id > 0 else user_id     # в группах не засоряем чат
        bot.send_message(target, tl(lang, 'ach_new', items=items), parse_mode='HTML')
    except Exception as e:
        print(f"[ДОСТИЖЕНИЯ] {e}")


def achievements_view(user_id):
    lang = get_lang(user_id)
    metrics = user_metrics(user_id)
    have = {r[0] for r in db("SELECT code FROM achievements WHERE user_id = ?", (user_id,), "all")}
    current, best = streaks(user_id)
    lines = [tl(lang, 'ach_title', done=len(have), total=len(ACHIEVEMENTS), streak=current, best=best)]
    for code, emoji, metric, goal in ACHIEVEMENTS:
        desc = tl(lang, METRIC_TEXT[metric], n=goal)
        if code in have:
            lines.append(f"✅ {emoji} <b>{tl(lang, 'a_' + code)}</b>\n      {desc}")
        else:
            value = min(metrics.get(metric, 0), goal)
            lines.append(f"🔒 {emoji} {tl(lang, 'a_' + code)}\n      {desc} ({value}/{goal})")
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(tl(lang, 'back'), callback_data="profile_back"))
    return "\n".join(lines), markup


# =====================================================================
#  КНОПКИ НОВЫХ ФУНКЦИЙ
# =====================================================================
def lang_markup():
    markup = types.InlineKeyboardMarkup(row_width=1)
    for code in LANG_ORDER:
        markup.add(types.InlineKeyboardButton(LANGS[code], callback_data=f"setlang_{code}"))
    return markup


COMMAND_TEXTS = {
    'ru': [
        ("start", "Запустить бота"),
        ("help", "Как пользоваться"),
        ("song", "Найти трек по названию (для групп)"),
        ("lang", "Выбрать язык"),
        ("artist", "Информация об исполнителе"),
        ("playlist", "Мои плейлисты и общий плейлист группы"),
        ("add", "Добавить трек в плейлист группы (ответом на аудио)"),
        ("suggest", "Что послушать: подборка для тебя"),
        ("achievements", "Мои достижения"),
        ("cancel", "Отменить действие"),
    ],
    'en': [
        ("start", "Start the bot"),
        ("help", "How to use"),
        ("song", "Find a track by name (for groups)"),
        ("lang", "Choose language"),
        ("artist", "Artist info and top tracks"),
        ("playlist", "Your playlists or the group's shared one"),
        ("add", "Add a track to the group playlist (reply to audio)"),
        ("suggest", "What to listen to: picks for you"),
        ("achievements", "My achievements"),
        ("cancel", "Cancel the action"),
    ],
    'uk': [
        ("start", "Запустити бота"),
        ("help", "Як користуватися"),
        ("song", "Знайти трек за назвою (для груп)"),
        ("lang", "Обрати мову"),
        ("artist", "Інформація про виконавця"),
        ("playlist", "Мої плейлисти та спільний плейлист групи"),
        ("add", "Додати трек до плейлиста групи (відповіддю на аудіо)"),
        ("suggest", "Що послухати: добірка для тебе"),
        ("achievements", "Мої досягнення"),
        ("cancel", "Скасувати дію"),
    ],
}


def apply_user_commands(chat_id, lang):
    """Ставит меню команд на выбранном языке для конкретного чата."""
    try:
        bot.set_my_commands(
            [types.BotCommand(c, d) for c, d in COMMAND_TEXTS.get(lang, COMMAND_TEXTS['ru'])],
            scope=types.BotCommandScopeChat(chat_id))
    except Exception as e:
        print(f"[КОМАНДЫ] {e}")


def handle_feature_callback(call, data):
    """Обрабатывает кнопки плейлистов, исполнителей, подписок, подборок, достижений и языка.
    Возвращает True, если кнопка была из этих функций."""
    user = call.from_user
    user_id = user.id
    chat_id = call.message.chat.id
    message_id = call.message.message_id
    lang = get_lang(user_id)

    if data == "noop":
        return True

    # --- язык ---
    if data == "lang_menu":
        safe_edit(tl(lang, 'lang_title'), chat_id, message_id, lang_markup())
        return True
    if data.startswith("setlang_"):
        new_lang = data.split("_", 1)[1]
        if new_lang in TEXTS:
            set_lang(user_id, new_lang)
            apply_user_commands(chat_id, new_lang)
            bot.send_message(chat_id, tl(new_lang, 'lang_set'), reply_markup=get_main_menu(user_id))
        return True

    # --- достижения, подписки ---
    if data == "ach":
        text, markup = achievements_view(user_id)
        safe_edit(text, chat_id, message_id, markup)
        return True
    if data == "subs":
        text, markup = subs_view(user_id)
        safe_edit(text, chat_id, message_id, markup)
        return True
    if data.startswith("unsub_"):
        db("DELETE FROM subscriptions WHERE user_id = ? AND artist_id = ?", (user_id, int(data.split("_")[1])))
        text, markup = subs_view(user_id)
        safe_edit(text, chat_id, message_id, markup)
        return True
    if data.startswith("sub_"):
        toggle_subscription(call, int(data.split("_")[1]))
        return True

    # --- списки «нажми на номер» (артист, подборка, новинка) ---
    if data.startswith("pk_"):
        _, token, index = data.split("_")
        entry = pick_cache.get((user_id, int(token)))
        if not entry or int(index) >= len(entry['items']):
            bot.send_message(chat_id, tl(lang, 'expired_search'))
            return True
        label, query = entry['items'][int(index)]
        threading.Thread(target=search_music, args=(call.message, query),
                         kwargs={'search_type': "Подборка", 'user': user}, daemon=True).start()
        return True
    if data in ("sg_refresh",):
        threading.Thread(target=send_suggestions, args=(chat_id, user, message_id, True), daemon=True).start()
        return True

    # --- информация об исполнителе из меню трека ---
    if data.startswith("about_"):
        _, req_user, msg_id = data.split("_")
        if str(user_id) != req_user:
            return True
        track = get_track(user_id, int(msg_id))
        if not track:
            bot.send_message(chat_id, tl(lang, 'expired_track'))
            return True
        threading.Thread(target=show_artist, args=(chat_id, user, track['performer']), daemon=True).start()
        return True

    # --- добавление трека в плейлист ---
    if data.startswith(("pladd_", "gpladd_", "plnew_", "plto_")):
        parts = data.split("_")
        kind = parts[0]
        if kind in ("pladd", "gpladd") and str(user_id) != parts[1]:
            return True
        msg_id = int(parts[-1])
        track = get_track(user_id, msg_id)
        if not track:
            bot.send_message(chat_id, tl(lang, 'expired_track'))
            return True
        if kind == "gpladd":
            if chat_id > 0:
                return True
            pid = group_playlist(chat_id, user_id)
            result = add_track_to_playlist(pid, track['file_id'], track['title'], track['performer'], user_id)
            bot.send_message(chat_id, add_track_result_text(lang, result, tl(lang, 'gpl_name')), parse_mode='HTML')
        elif kind == "pladd":
            rows = user_playlists(user_id)
            if not rows:
                create_and_add(chat_id, user_id, tl(lang, 'pl_default_name'), track)
            else:
                markup = types.InlineKeyboardMarkup(row_width=1)
                for pid, name, count in rows:
                    markup.add(types.InlineKeyboardButton(f"🎼 {short(name, 30)} ({count})", callback_data=f"plto_{pid}_{msg_id}"))
                markup.add(types.InlineKeyboardButton(tl(lang, 'pl_new'), callback_data=f"plnew_{msg_id}"))
                bot.send_message(chat_id, tl(lang, 'pl_pick'), reply_markup=markup)
        elif kind == "plto":
            pid = int(parts[1])
            pl = pl_row(pid)
            if not pl or pl['owner_id'] != user_id or pl['chat_id'] is not None:
                bot.send_message(chat_id, tl(lang, 'pl_not_yours'))
                return True
            result = add_track_to_playlist(pid, track['file_id'], track['title'], track['performer'], user_id)
            bot.send_message(chat_id, add_track_result_text(lang, result, pl['name']), parse_mode='HTML')
            if result == 'ok':
                check_achievements(user_id, chat_id)
        else:   # plnew
            waiting[user_id] = {'action': 'pl_name', 'msg_id': msg_id, 'ts': time.time()}
            bot.send_message(chat_id, tl(lang, 'pl_ask_name'))
        return True

    # --- просмотр и управление плейлистами ---
    if data == "pl_list":
        text, markup = playlists_view(user_id)
        safe_edit(text, chat_id, message_id, markup)
        return True
    if data == "pl_new":
        waiting[user_id] = {'action': 'pl_name', 'msg_id': 0, 'ts': time.time()}
        bot.send_message(chat_id, tl(lang, 'pl_ask_name'))
        return True
    if data.startswith("pl_"):
        parts = data.split("_")
        action, pid = parts[1], int(parts[2])
        pl = pl_row(pid)
        if not pl:
            bot.send_message(chat_id, tl(lang, 'pl_gone'))
            return True
        if not pl_can_view(user_id, chat_id, pl):
            bot.send_message(chat_id, tl(lang, 'pl_not_yours'))
            return True
        if action == "open":
            text, markup = playlist_view(user_id, pid, int(parts[3]))
            safe_edit(text, chat_id, message_id, markup)
        elif action == "play":
            row = db("SELECT file_id, title, performer FROM playlist_tracks WHERE id = ? AND playlist_id = ?",
                     (int(parts[3]), pid), "one")
            if row:
                try:
                    sent = bot.send_audio(chat_id, row[0], caption=CAPTION, timeout=60)
                    register_track(chat_id, user_id, sent, row[1], row[2])
                except Exception as e:
                    print(f"[ПЛЕЙЛИСТ ТРЕК] {e}")
                    report_error("Отправка трека из плейлиста", e, user_ctx(user))
        elif action == "rm":
            tid = int(parts[3])
            row = db("SELECT added_by FROM playlist_tracks WHERE id = ? AND playlist_id = ?", (tid, pid), "one")
            if row and pl_can_remove(user_id, chat_id, pl, row[0]):
                db("DELETE FROM playlist_tracks WHERE id = ?", (tid,))
                text, markup = playlist_view(user_id, pid, 0)
                safe_edit(text, chat_id, message_id, markup)
            elif row:
                bot.send_message(chat_id, tl(lang, 'pl_no_rights'))
        elif action == "all":
            threading.Thread(target=send_playlist_tracks, args=(chat_id, user, pid), daemon=True).start()
        elif action == "delask" and pl['chat_id'] is None:
            markup = types.InlineKeyboardMarkup()
            markup.row(types.InlineKeyboardButton(tl(lang, 'pl_yes'), callback_data=f"pl_delyes_{pid}"),
                       types.InlineKeyboardButton(tl(lang, 'pl_no'), callback_data=f"pl_open_{pid}_0"))
            safe_edit(tl(lang, 'pl_delete_ask', name=h(pl['name'])), chat_id, message_id, markup)
        elif action == "delyes" and pl['chat_id'] is None:
            db("DELETE FROM playlist_tracks WHERE playlist_id = ?", (pid,))
            db("DELETE FROM playlists WHERE id = ?", (pid,))
            text, markup = playlists_view(user_id)
            safe_edit(tl(lang, 'pl_deleted') + "\n\n" + text, chat_id, message_id, markup)
        return True
    return False


def get_waiting(user_id):
    state = waiting.get(user_id)
    if state and time.time() - state['ts'] > WAIT_TTL_SEC:
        waiting.pop(user_id, None)
        return None
    return state


def send_help(chat_id, user_id=None):
    lang = get_lang(user_id) if user_id else DEFAULT_LANG
    bot.send_message(chat_id, tl(lang, 'help', bot=BOT_USERNAME), parse_mode='HTML')


@bot.message_handler(commands=['start'])
def send_welcome(message):
    user = message.from_user
    existed = db("SELECT 1 FROM users WHERE user_id = ?", (user.id,), "one") is not None
    add_user(user.id, user.username, user.language_code)
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) > 1 and REF_CODE_RE.match(parts[1].strip()):
        try:
            record_ref(user.id, parts[1].strip(), is_new=not existed)
        except Exception as e:
            print(f"[ССЫЛКИ] {e}")
    lang = get_lang(user.id)
    name = h(user.first_name or tl(lang, 'friend'))
    text = tl(lang, 'welcome', name=name, bot=BOT_USERNAME, version=VERSION)
    bot.send_message(message.chat.id, text, parse_mode='HTML', reply_markup=get_main_menu(user.id))


@bot.message_handler(commands=['help'])
def help_command(message):
    send_help(message.chat.id, message.from_user.id)


@bot.message_handler(commands=['cancel'])
def cancel_command(message):
    waiting.pop(message.from_user.id, None)
    admin_states.pop(message.from_user.id, None)
    bot.reply_to(message, tr(message.from_user.id, 'cancelled'))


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


def addressed_to_me(message):
    """False, если команда в группе адресована другому боту (/cmd@другой_бот)."""
    first = (message.text or "").split()[0] if message.text else ""
    return not ('@' in first and first.split('@', 1)[1].lower() != BOT_USERNAME.lstrip('@').lower())


@bot.message_handler(commands=['lang', 'language'])
def lang_command(message):
    if message.from_user is None or not addressed_to_me(message):
        return
    add_user(message.from_user.id, message.from_user.username, message.from_user.language_code)
    bot.send_message(message.chat.id, tr(message.from_user.id, 'lang_title'), parse_mode='HTML', reply_markup=lang_markup())


@bot.message_handler(commands=['artist'])
def artist_command(message):
    user = message.from_user
    if user is None or not addressed_to_me(message):
        return
    add_user(user.id, user.username, user.language_code)
    parts = (message.text or "").split(maxsplit=1)
    name = parts[1].strip() if len(parts) > 1 else ""
    if not name and message.reply_to_message:
        audio = message.reply_to_message.audio
        name = (audio.performer if audio and audio.performer else (message.reply_to_message.text or "")).strip()
    if not name:
        bot.reply_to(message, tr(user.id, 'ar_usage'), parse_mode='HTML')
        return
    if too_fast(user.id):
        bot.reply_to(message, tr(user.id, 'flood'))
        return
    threading.Thread(target=show_artist, args=(message.chat.id, user, name[:100]), daemon=True).start()


@bot.message_handler(commands=['playlist', 'playlists'])
def playlist_command(message):
    user = message.from_user
    if user is None or not addressed_to_me(message):
        return
    add_user(user.id, user.username, user.language_code)
    if message.chat.type == 'private':
        text, markup = playlists_view(user.id)
    else:
        text, markup = playlist_view(user.id, group_playlist(message.chat.id, user.id), 0)
    bot.send_message(message.chat.id, text, parse_mode='HTML', reply_markup=markup)


@bot.message_handler(commands=['add'])
def add_to_group_playlist(message):
    user = message.from_user
    if user is None or not addressed_to_me(message):
        return
    add_user(user.id, user.username, user.language_code)
    lang = get_lang(user.id)
    if message.chat.type == 'private':
        bot.reply_to(message, tl(lang, 'gpl_only_group'))
        return
    audio = message.reply_to_message.audio if message.reply_to_message else None
    if not audio:
        bot.reply_to(message, tl(lang, 'gpl_add_hint'))
        return
    title = (audio.title or os.path.splitext(audio.file_name or "")[0] or "Unknown")[:120]
    performer = (audio.performer or "Unknown")[:120]
    pid = group_playlist(message.chat.id, user.id)
    result = add_track_to_playlist(pid, audio.file_id, title, performer, user.id)
    bot.reply_to(message, add_track_result_text(lang, result, tl(lang, 'gpl_name')), parse_mode='HTML')


@bot.message_handler(commands=['suggest'])
def suggest_command(message):
    user = message.from_user
    if user is None or message.chat.type != 'private':
        return
    add_user(user.id, user.username, user.language_code)
    threading.Thread(target=send_suggestions, args=(message.chat.id, user), daemon=True).start()


@bot.message_handler(commands=['achievements'])
def achievements_command(message):
    user = message.from_user
    if user is None or message.chat.type != 'private':
        return
    add_user(user.id, user.username, user.language_code)
    text, markup = achievements_view(user.id)
    bot.send_message(message.chat.id, text, parse_mode='HTML', reply_markup=markup)


@bot.message_handler(commands=['errtest'])
def error_test_command(message):
    if message.from_user is None or message.from_user.id != ADMIN_ID:
        return
    report_error("Проверка уведомлений", RuntimeError(f"Тест: админ получает сообщения об ошибках ({now_str()})"))


@bot.message_handler(commands=['song'])
def song_command(message):
    if message.from_user is None:
        return
    parts = (message.text or "").split(maxsplit=1)
    first = parts[0] if parts else ""
    if '@' in first and first.split('@', 1)[1].lower() != BOT_USERNAME.lstrip('@').lower():
        return   # команда адресована другому боту
    user = message.from_user
    add_user(user.id, user.username, user.language_code)
    lang = get_lang(user.id)
    query = parts[1].strip() if len(parts) > 1 else ""
    if not query and message.reply_to_message:      # /song в ответ на сообщение с названием
        query = (message.reply_to_message.text or message.reply_to_message.caption or "").strip()
    if not query:
        bot.reply_to(message, tl(lang, 'song_usage'), parse_mode='HTML')
        return
    if too_fast(user.id):
        bot.reply_to(message, tl(lang, 'flood'))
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
    add_user(user_id, user.username, user.language_code)
    lang = get_lang(user_id)

    # Кнопка меню (на любом языке) всегда отменяет незаконченные действия
    action = MENU_LOOKUP.get(text)
    if action:
        waiting.pop(user_id, None)
        admin_states.pop(user_id, None)

    if action == 'm_search':
        bot.reply_to(message, tl(lang, 'tip_search'))
        return
    if action == 'm_shazam':
        bot.reply_to(message, tl(lang, 'tip_shazam'))
        return
    if action == 'm_edit':
        waiting[user_id] = {'action': 'edit_audio', 'msg_id': 0, 'ts': time.time()}
        bot.reply_to(message, tl(lang, 'edit_intro'), parse_mode='HTML')
        return
    if action == 'm_playlists':
        pl_text, markup = playlists_view(user_id)
        bot.send_message(message.chat.id, pl_text, parse_mode='HTML', reply_markup=markup)
        return
    if action == 'm_suggest':
        threading.Thread(target=send_suggestions, args=(message.chat.id, user), daemon=True).start()
        return
    if action == 'm_profile':
        profile_text, markup = profile_view(user_id)
        bot.send_message(message.chat.id, profile_text, parse_mode='HTML', reply_markup=markup)
        return
    if action == 'm_top':
        top = get_global_top()
        if top:
            medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"]
            lines = [f"{medals[i]} {h(short(item[0] or 'Unknown', 60))} — {item[1]}" for i, item in enumerate(top)]
            bot.send_message(message.chat.id, tl(lang, 'top_title') + "\n\n" + "\n".join(lines), parse_mode='HTML')
        else:
            bot.send_message(message.chat.id, tl(lang, 'top_empty'))
        return
    if action == 'm_help':
        send_help(message.chat.id, user_id)
        return

    # Рассылка от админа
    if user_id == ADMIN_ID and admin_states.get(user_id) == 'waiting_broadcast':
        admin_states.pop(user_id, None)
        status = bot.reply_to(message, "📤 <b>Начинаю рассылку…</b>", parse_mode='HTML')
        threading.Thread(target=do_broadcast, args=(message.chat.id, status.message_id, text), daemon=True).start()
        return

    # Название нового плейлиста
    state = get_waiting(user_id)
    if state and state['action'] == 'pl_name':
        waiting.pop(user_id, None)
        name = re.sub(r'\s+', ' ', text).strip()[:40]
        if name:
            track = get_track(user_id, state['msg_id']) if state.get('msg_id') else None
            create_and_add(message.chat.id, user_id, name, track)
        return

    # Новое название / автор для трека
    state = get_waiting(user_id)
    if state and state['action'] in ('title', 'artist'):
        waiting.pop(user_id, None)
        status = bot.reply_to(message, tl(lang, 'ed_updating'))
        try:
            if state['action'] == 'title':
                apply_track_edit(message.chat.id, user_id, state['msg_id'], title=text)
            else:
                apply_track_edit(message.chat.id, user_id, state['msg_id'], performer=text)
            bot.edit_message_text(tl(lang, 'ed_done'), message.chat.id, status.message_id)
            write_log(user.username, user_id, "Редактор", text, "Данные изменены")
            bump(user_id, 'edits', message.chat.id)
        except UserError as e:
            safe_edit(str(e), message.chat.id, status.message_id)
        except Exception as e:
            print(f"[ОШИБКА РЕДАКТОРА] {e}")
            report_error("Редактор названий", e, user_ctx(user))
            safe_edit(tl(lang, 'ed_fail'), message.chat.id, status.message_id)
        return
    if state and state['action'] == 'edit_audio':
        bot.reply_to(message, tl(lang, 'ed_wait_audio'))
        return
    waiting.pop(user_id, None)

    if too_fast(user_id):
        bot.reply_to(message, tl(lang, 'flood'))
        return

    match = LINK_RE.search(text)
    if match:
        handle_link(message, match.group(0))
        return

    search_music(message, text[:150], search_type="Текст")


# =====================================================================
#  КНОПКИ
# =====================================================================
def send_lyrics(chat_id, reply_to_message, data, user_id=None):
    lang = get_lang(user_id) if user_id else DEFAULT_LANG
    bot.send_chat_action(chat_id, 'typing')
    lyrics, error = get_lyrics(data['performer'], data['title'])
    if lyrics:
        bot.send_message(chat_id, f"📜 <b>{h(data['performer'])} — {h(data['title'])}</b>\n\n{h(lyrics)}",
                         parse_mode='HTML', reply_to_message_id=reply_to_message.message_id)
        if user_id:
            bump(user_id, 'lyrics', chat_id)
    else:
        bot.send_message(chat_id, tl(lang, error))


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
    lang = get_lang(user_id)

    try:
        # --- плейлисты, исполнители, подписки, подборки, достижения, язык ---
        if not data.startswith("admin_") and handle_feature_callback(call, data):
            return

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
                bot.send_message(chat_id, tl(lang, 'expired_search'))
                return
            _, search_id, index, req_user_id = parts
            if str(user_id) != req_user_id:
                return
            search = user_search_cache.get(user_id)
            if not search or search['id'] != int(search_id) or int(index) >= len(search['entries']):
                bot.send_message(chat_id, tl(lang, 'expired_search'))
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
                bot.send_message(chat_id, tl(lang, 'expired_search'))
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
                bot.send_message(chat_id, tl(lang, 'expired_track'))
                return

            if parts[0] == "lyrics":
                send_lyrics(chat_id, call.message, track, user_id)
            elif parts[0] == "fav":
                added = add_to_favorites(user_id, f"{track['performer']} - {track['title']}")
                bot.send_message(chat_id, tl(lang, 'fav_added' if added else 'fav_exists'))
            else:
                action = parts[1]
                prompts = {"title": tl(lang, 'ed_title'), "artist": tl(lang, 'ed_artist'), "cover": tl(lang, 'ed_cover')}
                waiting[user_id] = {'action': action, 'msg_id': msg_id, 'ts': time.time()}
                bot.send_message(chat_id, prompts[action])
            return

        # --- профиль ---
        if data == "profile_back":
            text, markup = profile_view(user_id)
            safe_edit(text, chat_id, message_id, markup)
        elif data == "history":
            history = get_history(user_id)
            body = "\n".join(f"• {h(short(item or 'Unknown', 80))}" for item in history) if history else tl(lang, 'empty')
            safe_edit(f"{tl(lang, 'history_title')}\n\n{body}", chat_id, message_id, back_to_profile_markup(user_id=user_id))
        elif data == "show_favorites":
            favs = get_favorites(user_id)
            body = "\n".join(f"• {h(short(item, 80))}" for item in favs) if favs else tl(lang, 'favs_empty')
            clear_button = types.InlineKeyboardButton(tl(lang, 'clear'), callback_data="clear_favorites") if favs else None
            safe_edit(f"{tl(lang, 'favs_title')}\n\n{body}", chat_id, message_id,
                      back_to_profile_markup(clear_button, user_id))
        elif data == "clear_favorites":
            clear_favorites(user_id)
            safe_edit(tl(lang, 'favs_cleared'), chat_id, message_id, back_to_profile_markup(user_id=user_id))
    except Exception as e:
        print(f"[CALLBACK] {data}: {e}")
        report_error(f"Кнопка {data[:30]}", e, user_ctx(call.from_user))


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
        report_error("Обработка аудио/голосового", e, user_ctx(message.from_user))
        bot.reply_to(message, tr(message.from_user.id, 'file_error'))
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
            bot.reply_to(message, tr(user.id, 'edit_big'))
            return
        if not (title and performer):
            parsed_title, parsed_performer = clean_metadata(title or os.path.splitext(file_name)[0] or "Без названия",
                                                            performer or "Unknown")
            title = title or parsed_title
            performer = performer or parsed_performer
        title, performer = title[:120], performer[:120]

        status = bot.reply_to(message, tr(user.id, 'edit_accepting'))
        if message.content_type == 'audio':
            sent = bot.send_audio(chat_id, media.file_id, caption=CAPTION, timeout=60)
        else:
            audio = BytesIO(bot.download_file(bot.get_file(media.file_id).file_path))
            audio.name = file_name or "track.mp3"
            sent = send_audio_safe(chat_id, audio, title, performer)
        register_track(chat_id, user.id, sent, title, performer)
        waiting.pop(user.id, None)
        safe_edit(tr(user.id, 'edit_got', performer=h(performer), title=h(title)), chat_id, status.message_id)
        write_log(user.username, user.id, "Редактор", f"{performer} - {title}", "Файл получен")
    except Exception as e:
        print(f"[ОШИБКА РЕДАКТОРА (ФАЙЛ)] {e}")
        report_error("Редактор: приём файла", e, user_ctx(user))
        bot.reply_to(message, tr(user.id, 'edit_intake_fail'))


@bot.message_handler(content_types=['document'])
def handle_document(message):
    state = get_waiting(message.from_user.id)
    if not state or state['action'] != 'edit_audio':
        return
    lang = get_lang(message.from_user.id)
    doc = message.document
    ext = os.path.splitext(doc.file_name or "")[1].lower()
    if ext not in ('.mp3', '.m4a') and (doc.mime_type or '') not in ('audio/mpeg', 'audio/mp4', 'audio/x-m4a'):
        bot.reply_to(message, tl(lang, 'doc_bad'))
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
            bot.reply_to(message, tr(message.from_user.id, 'ed_need_audio'))
        return
    media = message.voice or message.video_note or message.audio
    if media.file_size and media.file_size > 20 * 1024 * 1024:
        bot.reply_to(message, tr(message.from_user.id, 'file_big'))
        return
    add_user(message.from_user.id, message.from_user.username, message.from_user.language_code)
    if too_fast(message.from_user.id):
        bot.reply_to(message, tr(message.from_user.id, 'flood'))
        return
    threading.Thread(target=shazam_worker, args=(message,), daemon=True).start()


@bot.message_handler(content_types=['photo'])
def handle_photo(message):
    user_id = message.from_user.id
    state = get_waiting(user_id)
    if not state or state['action'] != 'cover':
        return
    waiting.pop(user_id, None)
    lang = get_lang(user_id)
    status = bot.reply_to(message, tl(lang, 'ed_cover_wait'))
    try:
        file_info = bot.get_file(message.photo[-1].file_id)
        cover = bot.download_file(file_info.file_path)
        apply_track_edit(message.chat.id, user_id, state['msg_id'], cover_bytes=cover)
        bot.edit_message_text(tl(lang, 'ed_cover_done'), message.chat.id, status.message_id)
        bump(user_id, 'edits', message.chat.id)
    except UserError as e:
        safe_edit(str(e), message.chat.id, status.message_id)
    except Exception as e:
        print(f"[ОШИБКА ОБЛОЖКИ] {e}")
        report_error("Редактор: обложка", e, user_ctx(message.from_user))
        safe_edit(tl(lang, 'ed_cover_fail'), message.chat.id, status.message_id)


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
    threading.Thread(target=release_watcher, daemon=True).start()
    bot.exception_handler = AdminExceptionHandler()
    if SET_PROFILE_TEXTS:
        setup_bot_profile()
    print(f"✅ Бот версии {VERSION} успешно запущен! Админ-панель: /admin", flush=True)
    try:
        bot.send_message(ADMIN_ID, f"✅ Бот v{VERSION} запущен.\nЕсли появится ошибка, я пришлю её сюда. Проверка: /errtest")
    except Exception as e:
        print(f"[СТАРТ] не удалось написать админу: {e}")
    bot.infinity_polling(skip_pending=True, timeout=20, long_polling_timeout=20)
