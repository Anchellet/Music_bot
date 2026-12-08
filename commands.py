"""Команды бота: /start, /help, /song, /artist, /playlist и другие."""
import os
import random
import re
import threading

from achievements import achievements_view
from artists import show_artist
from config import BOT_USERNAME, VERSION, admin_states, bot, waiting
from database import REF_CODE_RE, add_track_to_playlist, add_user, db, get_lang, group_playlist, record_ref, touch_chat, tr
from bulk import handle_any_link
from helpers import h, too_fast
from keyboards import get_main_menu, lang_markup
from playlists import add_track_result_text, playlist_view, playlists_view
from search import search_music
from sources import LINK_RE
from suggestions import send_suggestions
from texts import DEFAULT_LANG, tl
from texts_data import START_PROMOS


def send_help(chat_id, user_id=None):
    lang = get_lang(user_id) if user_id else DEFAULT_LANG
    bot.send_message(chat_id, tl(lang, 'help', bot=BOT_USERNAME), parse_mode='HTML')


@bot.message_handler(commands=['start'])
def send_welcome(message):
    user = message.from_user
    existed = db("SELECT 1 FROM users WHERE user_id = ?", (user.id,), "one") is not None
    add_user(user.id, user.username, user.language_code)
    parts = (message.text or "").split(maxsplit=1)
    payload = parts[1].strip() if len(parts) > 1 else ""
    duel_match = re.fullmatch(r"duel_(\d+)", payload)
    if duel_match:
        from duels import accept_duel_link
        threading.Thread(target=accept_duel_link, args=(user, int(duel_match.group(1)), message.chat.id),
                         daemon=True).start()
        if existed:
            return                      # человек уже знает бота: приветствие не нужно, сразу дуэль
    elif payload and REF_CODE_RE.match(payload):
        try:
            record_ref(user.id, payload, is_new=not existed)
        except Exception as e:
            print(f"[ССЫЛКИ] {e}")
    lang = get_lang(user.id)
    name = h(user.first_name or tl(lang, 'friend'))
    text = tl(lang, 'welcome', name=name, bot=BOT_USERNAME, version=VERSION)
    promos = START_PROMOS.get(lang, START_PROMOS['ru'])
    bot.send_message(message.chat.id, text, parse_mode='HTML', reply_markup=get_main_menu(user.id))
    promo = random.choice(promos)
    bot.send_message(message.chat.id, '\U0001f4a1 ' + promo)


@bot.message_handler(commands=['help'])
def help_command(message):
    send_help(message.chat.id, message.from_user.id)


@bot.message_handler(commands=['cancel'])
def cancel_command(message):
    waiting.pop(message.from_user.id, None)
    admin_states.pop(message.from_user.id, None)
    bot.reply_to(message, tr(message.from_user.id, 'cancelled'))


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
    touch_chat(message.chat)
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
    touch_chat(message.chat)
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
        handle_any_link(message, match.group(0))
        return
    search_music(message, query[:150], search_type="Команда /song")
