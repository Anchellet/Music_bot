import os
import re
import sqlite3
import requests
import datetime
import time
import shutil
import tempfile
import itertools
from html import escape
import telebot
import yt_dlp
from telebot import types
from PIL import Image
from io import BytesIO
from urllib.parse import quote_plus

# --- НАСТРОЙКИ ---
BOT_TOKEN = os.environ["BOT_TOKEN"]
BOT_USERNAME = "@anchelletmusic_bot"
MAX_FILE_SIZE_MB = 49
DATA_DIR = os.environ.get("DATA_DIR", ".")  # папка для базы и логов
os.makedirs(DATA_DIR, exist_ok=True)
DB_FILE = os.path.join(DATA_DIR, "music_bot.db")
LOG_FILE = os.path.join(DATA_DIR, "bot_logs.txt")

# Токены берутся из переменных окружения, в коде их хранить нельзя
ADMIN_ID = 1684026167 
AUDD_API_TOKEN = os.environ["AUDD_API_TOKEN"]

bot = telebot.TeleBot(BOT_TOKEN)
user_search_cache = {}
user_tracks_data = {}
admin_states = {}
search_counter = itertools.count(1)
CAPTION = f"Скачано из: {BOT_USERNAME}"
MENU_BUTTONS = ("🎵 Поиск музыки", "🎤 Shazam (по аудио)", "👤 Мой профиль", "🔥 Топ запросов", "❓ Помощь")

# --- БАЗА ДАННЫХ ---
def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY, user_id INTEGER, query TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS favorites (id INTEGER PRIMARY KEY, user_id INTEGER, query TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, username TEXT, join_date TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS inline_cache (query TEXT PRIMARY KEY, file_id TEXT, title TEXT, performer TEXT)''')
    conn.commit()
    conn.close()

def add_user(user_id, username):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    date = datetime.datetime.now().strftime("%Y-%m-%d")
    cursor.execute("INSERT OR IGNORE INTO users (user_id, username, join_date) VALUES (?, ?, ?)", (user_id, username, date))
    conn.commit()
    conn.close()

def get_all_users():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM users")
    rows = cursor.fetchall()
    conn.close()
    return [row[0] for row in rows]

def save_to_db(user_id, query):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO history (user_id, query) VALUES (?, ?)", (user_id, query))
    conn.commit()
    conn.close()

def get_stats(user_id):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM history WHERE user_id = ?", (user_id,))
    count = cursor.fetchone()[0]
    conn.close()
    return count

def get_history(user_id):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT query FROM history WHERE user_id = ? ORDER BY id DESC LIMIT 10", (user_id,))
    rows = cursor.fetchall()
    conn.close()
    return [row[0] for row in rows]

def add_to_favorites(user_id, query):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM favorites WHERE user_id = ? AND query = ?", (user_id, query))
    added = cursor.fetchone() is None
    if added:
        cursor.execute("INSERT INTO favorites (user_id, query) VALUES (?, ?)", (user_id, query))
        conn.commit()
    conn.close()
    return added

def get_favorites(user_id):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT query FROM favorites WHERE user_id = ? ORDER BY id DESC LIMIT 30", (user_id,))
    rows = cursor.fetchall()
    conn.close()
    return [row[0] for row in rows]

def get_global_top():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT query, COUNT(*) as count FROM history GROUP BY query ORDER BY count DESC LIMIT 5")
    rows = cursor.fetchall()
    conn.close()
    return rows

def save_inline_cache(query, file_id, title, performer):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO inline_cache (query, file_id, title, performer) VALUES (?, ?, ?, ?)", (query.lower(), file_id, title, performer))
    conn.commit()
    conn.close()

def get_inline_cache(query):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT file_id, title, performer FROM inline_cache WHERE query = ?", (query.lower(),))
    row = cursor.fetchone()
    if not row:
        # частичное совпадение: все слова запроса есть в названии
        words = query.lower().split()
        if words:
            where = " AND ".join(["instr(query, ?) > 0"] * len(words))
            cursor.execute(f"SELECT file_id, title, performer FROM inline_cache WHERE {where} LIMIT 1", words)
            row = cursor.fetchone()
    conn.close()
    return row

def get_total_stats():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM users")
    users = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM history")
    tracks = cursor.fetchone()[0]
    conn.close()
    return users, tracks

# --- ЛОГИРОВАНИЕ ---
def write_log(username, user_id, search_type, query, selected=""):
    try:
        time_now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        uname = f"@{username}" if username else f"User_{user_id}"
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{time_now}] {uname} - {user_id} - {search_type} - Искал: {query} - Выбрал: {selected}\n")
    except Exception as e:
        print(f"Ошибка логирования: {e}")

# --- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ---
def clear_old_files():
    shutil.rmtree('downloads', ignore_errors=True)
    os.makedirs('downloads', exist_ok=True)

def make_temp_dir():
    # отдельная папка на каждую операцию, чтобы файлы не перетирали друг друга
    os.makedirs('downloads', exist_ok=True)
    return tempfile.mkdtemp(dir='downloads')

def format_duration(seconds):
    if not seconds: return "0:00"
    minutes, secs = divmod(int(seconds), 60)
    return f"{minutes}:{secs:02d}"

def make_thumb(image_bytes, path):
    img = Image.open(BytesIO(image_bytes)).convert('RGB')
    img.thumbnail((320, 320))
    img.save(path, "JPEG")

def clean_metadata(title, uploader):
    title = title or 'Unknown'
    uploader = uploader or 'Unknown'
    clean_title = re.sub(r'[\(\[].*?[\)\]]', '', title)
    garbage_words = ['official video', 'official audio', 'lyrics', 'lyric video', 'remastered', 'hd', 'hq', 'music video', 'clip']
    for word in garbage_words:
        clean_title = re.sub(rf'\b{word}\b', '', clean_title, flags=re.IGNORECASE)
    clean_title = clean_title.strip(" -_|")

    if ' - ' in clean_title:
        parts = clean_title.split(' - ', 1)
        artist = parts[0].strip()
        track_name = parts[1].strip()
    else:
        artist = uploader.replace(' - Topic', '').strip()
        track_name = clean_title
    return track_name if track_name else title, artist if artist else uploader

def get_lyrics(artist, title):
    """Возвращает (текст, None) или (None, причина)."""
    url = f"https://api.lyrics.ovh/v1/{quote_plus(artist.strip(), safe='').replace('+', '%20')}/{quote_plus(title.strip(), safe='').replace('+', '%20')}"
    for attempt in range(2):
        try:
            response = requests.get(url, timeout=15)
            if response.status_code == 404:
                return None, "❌ Текст для этой песни не найден в базе."
            response.raise_for_status()
            lyrics = response.json().get('lyrics')
            if not lyrics:
                return None, "❌ Текст для этой песни не найден в базе."
            if len(lyrics) > 3500:
                lyrics = lyrics[:3500] + "...\n\n(Текст обрезан)"
            return lyrics, None
        except Exception as e:
            print(f"[ОШИБКА ТЕКСТА] попытка {attempt + 1}: {e}")
    return None, "⚠️ Сервис текстов сейчас не отвечает. Попробуй позже."

# --- КЛАВИАТУРЫ ---
def get_main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        types.KeyboardButton("🎵 Поиск музыки"), 
        types.KeyboardButton("🎤 Shazam (по аудио)")
    )
    markup.add(
        types.KeyboardButton("👤 Мой профиль"), 
        types.KeyboardButton("🔥 Топ запросов")
    )
    markup.add(types.KeyboardButton("❓ Помощь"))
    return markup

def get_track_edit_menu(user_id, msg_id):
    markup = types.InlineKeyboardMarkup(row_width=3)
    markup.add(
        types.InlineKeyboardButton("✏️ Название", callback_data=f"ed_title_{user_id}_{msg_id}"),
        types.InlineKeyboardButton("👤 Автор", callback_data=f"ed_artist_{user_id}_{msg_id}"),
        types.InlineKeyboardButton("🖼 Обложка", callback_data=f"ed_cover_{user_id}_{msg_id}")
    )
    markup.add(
        types.InlineKeyboardButton("📜 Текст песни", callback_data=f"lyrics_{user_id}_{msg_id}"),
        types.InlineKeyboardButton("❤️ В избранное", callback_data=f"fav_track_{user_id}_{msg_id}")
    )
    markup.add(types.InlineKeyboardButton("⬅️ Назад к поиску", callback_data=f"back_search_{user_id}"))
    return markup

def generate_search_message(user_id):
    search = user_search_cache.get(user_id)
    if not search:
        return None, None
    search_id, entries = search['id'], search['entries']

    markup = types.InlineKeyboardMarkup(row_width=1)
    text = "🎧 <b>Выбери нужный трек:</b>\n\n"
    
    for i, entry in enumerate(entries):
        title = escape(entry.get('title') or 'Unknown')
        duration = format_duration(entry.get('duration'))
        uploader = escape(entry.get('uploader') or 'Unknown')
        text += f"{i+1}. <b>{title}</b>\n👤 {uploader} | ⏱ {duration}\n\n"
        markup.add(types.InlineKeyboardButton(f"Скачать {i+1}", callback_data=f"dl_{search_id}_{i}_{user_id}"))
        
    markup.add(types.InlineKeyboardButton("❌ Отмена", callback_data="back_to_menu"))
    return text, markup

def ydl_base():
    opts = {'quiet': True, 'no_warnings': True, 'noplaylist': True, 'socket_timeout': 20}
    if os.path.exists('cookies.txt'):  # необязательно: куки YouTube
        opts['cookiefile'] = 'cookies.txt'
    return opts

# --- ПОИСК ---
def search_music(message, query, search_type="Текст"):
    bot.send_chat_action(message.chat.id, 'typing')
    msg = bot.reply_to(message, f"🔍 Ищу: <b>{escape(query[:200])}</b>...", parse_mode='HTML')
    write_log(message.from_user.username, message.from_user.id, search_type, query)

    clean_query = query.replace('-', ' ').strip()
    words = clean_query.split()
    queries_to_try = [clean_query]
    if len(words) > 1: queries_to_try.append(words[0])
    
    ydl_opts = {**ydl_base(), 'extract_flat': True, 'socket_timeout': 15}
    
    try:
        info = None
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            for q in queries_to_try:
                result = ydl.extract_info(f"ytsearch3:{q}", download=False)
                if result and result.get('entries'):
                    info = result
                    break 

        if not info or 'entries' not in info or not info['entries']:
            bot.edit_message_text("❌ Ничего не найдено. Попробуй изменить запрос.", message.chat.id, msg.message_id)
            return

        user_search_cache[message.from_user.id] = {'id': next(search_counter), 'entries': list(info['entries'])}
        text, markup = generate_search_message(message.from_user.id)
        bot.edit_message_text(text, message.chat.id, msg.message_id, parse_mode='HTML', reply_markup=markup)
    except Exception as e:
        print(f"[ОШИБКА ПОИСКА] {e}")
        bot.edit_message_text(f"❌ Ошибка поиска. Попробуй еще раз.", message.chat.id, msg.message_id)

# --- СКАЧИВАНИЕ ---
def send_track(chat_id, user_id, audio, title, performer, thumb_path=None):
    """Отправляет аудио, запоминает его и вешает кнопки редактирования."""
    thumb = open(thumb_path, 'rb') if thumb_path and os.path.exists(thumb_path) else None
    try:
        sent = bot.send_audio(chat_id, audio, title=title, performer=performer, thumb=thumb, caption=CAPTION, timeout=120)
    finally:
        if thumb: thumb.close()

    user_tracks_data[(user_id, sent.message_id)] = {
        'file_id': sent.audio.file_id,
        'thumb_id': sent.audio.thumb.file_id if sent.audio.thumb else None,
        'title': title,
        'performer': performer,
        'msg_id': sent.message_id
    }
    bot.edit_message_reply_markup(chat_id, sent.message_id, reply_markup=get_track_edit_menu(user_id, sent.message_id))
    return sent

def resend_track(chat_id, user_id, data, new_thumb=None):
    """Telegram не меняет теги и обложку при отправке по file_id, поэтому файл загружается заново."""
    work_dir = make_temp_dir()
    try:
        audio_bytes = bot.download_file(bot.get_file(data['file_id']).file_path)
        thumb_path = os.path.join(work_dir, 'thumb.jpg')
        if new_thumb:
            make_thumb(new_thumb, thumb_path)
        elif data['thumb_id']:
            make_thumb(bot.download_file(bot.get_file(data['thumb_id']).file_path), thumb_path)

        audio = types.InputFile(BytesIO(audio_bytes), file_name='track.mp3')
        send_track(chat_id, user_id, audio, data['title'], data['performer'], thumb_path)

        user_tracks_data.pop((user_id, data['msg_id']), None)
        try: bot.delete_message(chat_id, data['msg_id'])
        except Exception: pass
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

def download_specific_track(call, search_id, index):
    user_id = call.from_user.id
    search = user_search_cache.get(user_id)

    if not search or search['id'] != search_id or index >= len(search['entries']):
        bot.send_message(call.message.chat.id, "Сессия поиска истекла. Напиши запрос заново.")
        return

    entry = search['entries'][index]
    video_url = entry.get('url') or f"https://youtube.com/watch?v={entry.get('id')}"
    raw_title = entry.get('title') or 'Unknown'
    title, performer = clean_metadata(raw_title, entry.get('uploader'))

    bot.edit_message_text(f"⏳ Скачиваю: <b>{escape(title)}</b>...", call.message.chat.id, call.message.message_id, parse_mode='HTML')
    bot.send_chat_action(call.message.chat.id, 'record_audio')

    work_dir = None
    try:
        work_dir = make_temp_dir()
        safe_filename = os.path.join(work_dir, 'audio')
        mp3_file = f"{safe_filename}.mp3"

        ydl_opts = {
            **ydl_base(),
            'format': 'bestaudio/best',
            'postprocessors': [{'key': 'FFmpegExtractAudio', 'preferredcodec': 'mp3', 'preferredquality': '128'}],
            'outtmpl': f'{safe_filename}.%(ext)s',
            'noprogress': True,
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(video_url, download=True)
        except Exception as yt_err:
            # YouTube не отдал трек (блокировка IP хостинга) -> ищем тот же трек в SoundCloud
            print(f"[YouTube не отдал трек, пробую SoundCloud] {yt_err}")
            sc_opts = dict(ydl_opts)
            sc_opts.pop('cookiefile', None)
            with yt_dlp.YoutubeDL(sc_opts) as ydl:
                res = ydl.extract_info(f"scsearch1:{performer} {title}", download=True)
            sc_entries = (res or {}).get('entries') or []
            if not sc_entries:
                raise yt_err
            info = sc_entries[0]

        if not os.path.exists(mp3_file):
            raise FileNotFoundError("Файл не создался.")

        file_size = os.path.getsize(mp3_file) / (1024 * 1024)
        if file_size > MAX_FILE_SIZE_MB:
            bot.edit_message_text(f"❌ Файл слишком большой ({file_size:.1f} МБ).", call.message.chat.id, call.message.message_id)
            return

        thumb_path = os.path.join(work_dir, 'thumb.jpg')
        thumb_url = info.get('thumbnail')
        if thumb_url:
            try:
                make_thumb(requests.get(thumb_url, timeout=5).content, thumb_path)
            except Exception as e:
                print(f"[ОШИБКА ОБЛОЖКИ] {e}")

        with open(mp3_file, 'rb') as audio:
            sent_msg = send_track(call.message.chat.id, user_id, audio, title, performer, thumb_path)

        save_to_db(user_id, raw_title)
        save_inline_cache(f"{performer} {title}", sent_msg.audio.file_id, title, performer)
        write_log(call.from_user.username, user_id, "Выбор трека", title, "Успешно скачан")
        bot.delete_message(call.message.chat.id, call.message.message_id)

    except Exception as e:
        print(f"[ОШИБКА] {e}")
        bot.edit_message_text(f"❌ Ошибка скачивания: {str(e)[:100]}", call.message.chat.id, call.message.message_id)
    finally:
        if work_dir: shutil.rmtree(work_dir, ignore_errors=True)

# --- SHAZAM РЕЖИМ ---
def process_shazam(file_path, message):
    bot.send_chat_action(message.chat.id, 'typing')
    msg = bot.reply_to(message, "🎧 Слушаю и пытаюсь распознать...")
    try:
        with open(file_path, 'rb') as f:
            response = requests.post(
                'https://api.audd.io/',
                data={'api_token': AUDD_API_TOKEN, 'return': 'apple_music,spotify'},
                files={'file': f},
                timeout=20
            ).json()

        if response.get('status') == 'success' and response.get('result'):
            result = response['result']
            artist = result.get('artist')
            title = result.get('title')
            
            if artist and title:
                bot.edit_message_text(f"✅ Распознано: <b>{escape(artist)} - {escape(title)}</b>\nИщу на YouTube...", message.chat.id, msg.message_id, parse_mode='HTML')
                write_log(message.from_user.username, message.from_user.id, "Shazam", f"{artist} {title}")
                search_music(message, f"{artist} {title}", search_type="Shazam")
                return
                
        bot.edit_message_text("❌ Не удалось распознать трек. Попробуй сделать запись качественнее.", message.chat.id, msg.message_id)
    except Exception as e:
        # подробности только в консоль, чтобы в чат не утекли служебные данные
        print(f"[ОШИБКА SHAZAM] {e}")
        bot.edit_message_text("❌ Ошибка Shazam. Попробуй еще раз.", message.chat.id, msg.message_id)
    finally:
        if os.path.exists(file_path): os.remove(file_path)

# --- ОБРАБОТЧИКИ ---
def get_waiting(user_id):
    for (uid, _), data in list(user_tracks_data.items()):
        if uid == user_id and 'status' in data:
            return data
    return None

def clear_waiting(user_id):
    for (uid, _), data in list(user_tracks_data.items()):
        if uid == user_id:
            data.pop('status', None)

@bot.message_handler(commands=['start'])
def send_welcome(message):
    init_db()
    add_user(message.from_user.id, message.from_user.username)
    text = ("👋 <b>Привет! Я твой музыкальный бот.</b>\n"
            "<i>Версия: beta 0.3</i>\n\n"
            "🔍 Напиши название трека\n"
            "🎤 Или нажми 'Shazam' и отправь голосовое/аудио\n"
            "🤖 А еще я умею работать инлайн: набери @anchelletmusic_bot в любом чате!")
    bot.send_message(message.chat.id, text, parse_mode='HTML', reply_markup=get_main_menu())

@bot.message_handler(commands=['admin'])
def admin_panel(message):
    if message.from_user.id != ADMIN_ID:
        return
    users, tracks = get_total_stats()
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("📢 Сделать рассылку", callback_data="admin_broadcast"),
        types.InlineKeyboardButton("📊 Обновить статистику", callback_data="admin_stats")
    )
    text = f"👑 <b>Админ-панель</b>\n\n👥 Пользователей: <b>{users}</b>\n🎵 Скачано треков: <b>{tracks}</b>"
    bot.send_message(message.chat.id, text, parse_mode='HTML', reply_markup=markup)

@bot.message_handler(content_types=['text'])
def handle_text(message):
    text = message.text.strip()
    if text.startswith('/'): return
    user_id = message.from_user.id
    add_user(user_id, message.from_user.username)

    if user_id == ADMIN_ID and user_id in admin_states and admin_states[user_id] == 'waiting_broadcast':
        del admin_states[user_id]
        users = get_all_users()
        success = 0
        msg_status = bot.reply_to(message, f"Начинаю рассылку для {len(users)} чел...")
        for u in users:
            try:
                try:
                    bot.send_message(u, f"📢 <b>Сообщение от админа:</b>\n\n{text}", parse_mode='HTML')
                except telebot.apihelper.ApiTelegramException as e:
                    if "parse entities" not in str(e): raise
                    bot.send_message(u, f"📢 Сообщение от админа:\n\n{text}")
                success += 1
                time.sleep(0.05)
            except Exception as e: print(f"[РАССЫЛКА] {u}: {e}")
        bot.edit_message_text(f"✅ Рассылка завершена. Успешно: {success}/{len(users)}", message.chat.id, msg_status.message_id)
        return

    # нажатие кнопки меню отменяет незаконченное редактирование
    if text in MENU_BUTTONS:
        clear_waiting(user_id)

    if text == "🎵 Поиск музыки":
        bot.reply_to(message, "Просто напиши название трека! 🎶")
        return
    elif text == "🎤 Shazam (по аудио)":
        bot.reply_to(message, "Отправь мне голосовое сообщение с играющей музыкой или аудиофайл, и я найду этот трек!")
        return
    elif text == "👤 Мой профиль":
        count = get_stats(user_id)
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.add(types.InlineKeyboardButton("📜 История", callback_data="history"), types.InlineKeyboardButton("❤️ Избранное", callback_data="show_favorites"))
        bot.send_message(message.chat.id, f"👤 <b>Твой профиль</b>\n\nВсего найдено: <b>{count}</b>", parse_mode='HTML', reply_markup=markup)
        return
    elif text == "🔥 Топ запросов":
        top = get_global_top()
        top_text = "🔥 <b>Топ-5:</b>\n\n" + "\n".join([f"{i+1}. {escape(item[0] or 'Unknown')} — {item[1]} раз" for i, item in enumerate(top)]) if top else "Пока нет данных."
        bot.send_message(message.chat.id, top_text, parse_mode='HTML')
        return
    elif text == "❓ Помощь":
        bot.send_message(message.chat.id, "🤖 <b>Как мной пользоваться:</b>\n1. Пиши текст для поиска.\n2. Жми 'Shazam', если не знаешь название.\n3. В любом чате пиши @anchelletmusic_bot и название песни.\n4. Под треком есть кнопки для изменения данных.", parse_mode='HTML')
        return

    data = get_waiting(user_id)
    if data and data['status'] in ('waiting_title', 'waiting_artist'):
        field = 'title' if data.pop('status') == 'waiting_title' else 'performer'
        old_value = data[field]
        data[field] = text
        try:
            resend_track(message.chat.id, user_id, data)
            bot.reply_to(message, "✅ Обновлено!")
            write_log(message.from_user.username, user_id, "Редактор", text, "Данные изменены")
        except Exception as e:
            data[field] = old_value
            print(f"[ОШИБКА РЕДАКТОРА] {e}")
            bot.reply_to(message, "❌ Не удалось обновить трек (файлы больше 20 МБ изменить нельзя).")
        return
    clear_waiting(user_id)

    search_music(message, text, search_type="Текст")

@bot.callback_query_handler(func=lambda call: True)
def callback_inline(call):
    bot.answer_callback_query(call.id) 
    user_id = call.from_user.id
    
    if call.data.startswith("admin_") and user_id != ADMIN_ID:
        return

    if call.data == "admin_broadcast":
        admin_states[user_id] = 'waiting_broadcast'
        bot.send_message(call.message.chat.id, "Отправь мне текст для рассылки:")
    elif call.data == "admin_stats":
        users, tracks = get_total_stats()
        text = f"👑 <b>Админ-панель</b>\n\n👥 Пользователей: <b>{users}</b>\n🎵 Скачано треков: <b>{tracks}</b>"
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, parse_mode='HTML')

    elif call.data.startswith("dl_"):
        parts = call.data.split("_")
        if len(parts) != 4:  # кнопки от старой версии бота
            bot.send_message(call.message.chat.id, "Сессия поиска истекла. Напиши запрос заново.")
            return
        _, search_id, index, req_user_id = parts
        if str(user_id) != req_user_id: return
        download_specific_track(call, int(search_id), int(index))

    elif call.data.startswith("back_search_"):
        req_user_id = call.data.split("_")[2]
        if str(user_id) != req_user_id: return
        text, markup = generate_search_message(user_id)
        if text and markup: bot.send_message(call.message.chat.id, text, parse_mode='HTML', reply_markup=markup)
        else: bot.send_message(call.message.chat.id, "Список устарел. Напиши запрос заново.")
            
    elif call.data.startswith(("lyrics_", "ed_", "fav_track_")):
        parts = call.data.split("_")
        req_user_id, msg_id = parts[-2], parts[-1]
        if str(user_id) != req_user_id: return
        data = user_tracks_data.get((user_id, int(msg_id)))
        if not data:
            bot.send_message(call.message.chat.id, "Данные трека устарели. Скачай его заново.")
            return

        if parts[0] == "lyrics":
            bot.send_chat_action(call.message.chat.id, 'typing')
            lyrics, error = get_lyrics(data['performer'], data['title'])
            if lyrics:
                bot.reply_to(call.message, f"📜 <b>Текст песни:</b>\n\n{escape(lyrics, quote=False)}", parse_mode='HTML')
            else:
                bot.send_message(call.message.chat.id, error)

        elif parts[0] == "fav":
            added = add_to_favorites(user_id, f"{data['performer']} - {data['title']}")
            bot.send_message(call.message.chat.id, "❤️ Добавлено в избранное!" if added else "Этот трек уже в избранном.")

        else:
            prompts = {
                "title": "✏️ Отправь мне новое название:",
                "artist": "👤 Отправь мне нового автора:",
                "cover": "🖼 Отправь мне новую фотографию:"
            }
            action = parts[1]
            clear_waiting(user_id)
            data['status'] = f"waiting_{action}"
            bot.send_message(call.message.chat.id, prompts[action])
            

    elif call.data == "history":
        history = get_history(user_id)
        text = "📜 <b>История:</b>\n\n" + "\n".join([f"• {escape(item or 'Unknown')}" for item in history]) if history else "Пусто."
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, parse_mode='HTML')
    elif call.data == "show_favorites":
        favs = get_favorites(user_id)
        text = "❤️ <b>Избранное:</b>\n\n" + "\n".join([f"• {escape(item)}" for item in favs]) if favs else "Пусто."
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, parse_mode='HTML')
    elif call.data == "back_to_menu":
        bot.delete_message(call.message.chat.id, call.message.message_id)

@bot.message_handler(content_types=['voice', 'video_note', 'audio'])
def handle_voice(message):
    work_dir = None
    try:
        media = message.voice or message.video_note or message.audio
        if media.file_size and media.file_size > 20 * 1024 * 1024:
            bot.reply_to(message, "❌ Файл больше 20 МБ. Отправь фрагмент покороче.")
            return
        add_user(message.from_user.id, message.from_user.username)
        file_info = bot.get_file(media.file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        ext = os.path.splitext(file_info.file_path)[1] or '.mp3'
        work_dir = make_temp_dir()
        input_file = os.path.join(work_dir, f"input{ext}")

        with open(input_file, 'wb') as new_file: new_file.write(downloaded_file)

        process_shazam(input_file, message)

    except Exception as e:
        print(f"[ОШИБКА ФАЙЛА] {e}")
        bot.reply_to(message, "❌ Ошибка обработки файла.")
    finally:
        if work_dir: shutil.rmtree(work_dir, ignore_errors=True)

@bot.message_handler(content_types=['photo'])
def handle_photo(message):
    user_id = message.from_user.id
    data = get_waiting(user_id)
    if not data or data['status'] != 'waiting_cover':
        return
    try:
        file_info = bot.get_file(message.photo[-1].file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        del data['status']
        resend_track(message.chat.id, user_id, data, new_thumb=downloaded_file)
        bot.reply_to(message, "✅ Обложка обновлена!")
    except Exception as e:
        print(f"[ОШИБКА ОБЛОЖКИ] {e}")
        bot.reply_to(message, "❌ Не удалось обновить обложку.")

@bot.inline_handler(lambda query: len(query.query) > 2)
def query_text(inline_query):
    try:
        query = inline_query.query.strip()
        
        cached = get_inline_cache(query)
        if cached:
            file_id, title, performer = cached
            r = types.InlineQueryResultCachedAudio(id='1', audio_file_id=file_id, caption=CAPTION)
            bot.answer_inline_query(inline_query.id, [r], cache_time=60)
            return

        r = types.InlineQueryResultArticle(
            id='2', title=f"🔍 Найти и скачать: {query}",
            description="Трека нет в кэше. Нажми, чтобы открыть бота и скачать его.",
            input_message_content=types.InputTextMessageContent(
                message_text=f"🎵 <b>Ты искал:</b> {escape(query)}\n\nНажми на ссылку ниже, чтобы скачать этот трек в боте!\n👉 {BOT_USERNAME}",
                parse_mode='HTML'
            )
        )
        bot.answer_inline_query(inline_query.id, [r], cache_time=1)
    except Exception as e:
        print(f"Ошибка инлайна: {e}")

if __name__ == '__main__':
    clear_old_files()
    init_db()
    print("✅ Бот версии beta 0.3 успешно запущен! Админ-панель: /admin")
    bot.polling(none_stop=True)