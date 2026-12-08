"""Поиск музыки и список результатов."""
import time

from telebot import types

from config import bot, search_counter, user_search_cache
from database import get_lang, save_search
from errors import report_error, user_ctx
from helpers import format_duration, h, safe_edit, short, write_log
from sources import search_tracks
from texts import tl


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
        source = {'yt': 'YouTube', 'sc': 'SoundCloud'}.get(entry.get('source'), 'Music')
        text += (f"{NUMBER_EMOJI[i]} <b>{h(short(entry['title'], 60))}</b>\n"
                 f"??<i>{h(short(entry['uploader'], 35))}</i> ? {format_duration(entry['duration'])} ? {source}\n\n")
        buttons.append(types.InlineKeyboardButton(f"⬇️ {i + 1}", callback_data=f"dl_{search['id']}_{i}_{user_id}"))
    text += tl(lang, 'tap_number')
    markup.row(*buttons)
    markup.add(types.InlineKeyboardButton(tl(lang, 'close'), callback_data="back_to_menu"))
    return text, markup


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
