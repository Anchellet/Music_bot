"""Мелкие вспомогательные функции: форматирование, логи, обложки, обработка названий."""
import ctypes
import datetime
import gc
import os
import re
import shutil
import subprocess
import tempfile
import time
from collections import deque
from html import escape
from io import BytesIO

import requests
from PIL import Image
from PIL import ImageOps
from telebot import types

from config import DOWNLOADS, FLOOD_GAP_SEC, LOG_FILE, LOG_MAX_BYTES, WAIT_TTL_SEC, bot, last_action, waiting
from texts import COMMAND_TEXTS


_last_trim = [0.0]


def trim_memory(force=False):
    """Освобождает память: сборка мусора и возврат неиспользуемых страниц системе (Python сам этого не делает).
    Без force вызывается не чаще раза в минуту."""
    now = time.time()
    if not force and now - _last_trim[0] < 60:
        return
    _last_trim[0] = now
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:
        pass                          # не glibc (например Alpine): ничего страшного


def h(value):
    return escape(str(value if value is not None else ""), quote=False)


def now_str():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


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


def apply_user_commands(chat_id, lang):
    """Ставит меню команд на выбранном языке для конкретного чата."""
    try:
        bot.set_my_commands(
            [types.BotCommand(c, d) for c, d in COMMAND_TEXTS.get(lang, COMMAND_TEXTS['ru'])],
            scope=types.BotCommandScopeChat(chat_id))
    except Exception as e:
        print(f"[КОМАНДЫ] {e}")


def get_waiting(user_id):
    state = waiting.get(user_id)
    if state and time.time() - state['ts'] > WAIT_TTL_SEC:
        waiting.pop(user_id, None)
        return None
    return state
