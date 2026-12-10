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
PAGE_SIZE = 5           # треков на странице
SEARCH_LIMIT = 20       # сколько треков запрашивать всего


def filtered_entries(search):
    entries = search.get('entries', [])
    mode = search.get('filter', 'all')
    if mode == 'short':
        return [e for e in entries if e.get('duration') is None or e.get('duration') <= 300]
    if mode == 'original':
        return [e for e in entries if not any(w in e.get('title', '').casefold() for w in
                ('remix', 'cover', 'live', 'karaoke', 'slowed', 'sped up'))]
    if mode in ('yt', 'sc', 'deezer', 'bandcamp'):
        return [e for e in entries if e.get('source') == mode]
    return entries


def generate_search_message(user_id):
    search = user_search_cache.get(user_id)
    if not search:
        return None, None
    lang = get_lang(user_id)
    entries = filtered_entries(search)
    markup = types.InlineKeyboardMarkup(row_width=5)
    text = tl(lang, 'found_hdr', q=h(short(search['query'], 50))) + "\n\n"
    pages = max(1, (len(entries) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(search.get('page', 0), pages - 1))
    start = page * PAGE_SIZE
    buttons = []
    for i, entry in enumerate(entries[start:start + PAGE_SIZE]):
        source = {'yt': 'YouTube', 'sc': 'SoundCloud', 'deezer': 'Deezer', 'bandcamp': 'Bandcamp'}.get(entry.get('source'), 'Music')
        prefix = tl(lang, 'sr_suggested') if entry.get('suggested') else ""
        details = []                                    # неизвестные автора и длительность не показываем
        if entry.get('uploader') and entry['uploader'] != 'Unknown':
            details.append(f"<i>{h(short(entry['uploader'], 35))}</i>")
        if entry.get('duration'):
            details.append(format_duration(entry['duration']))
        details.append(source)
        text += (f"{NUMBER_EMOJI[i]} <b>{prefix}{h(short(entry['title'], 60))}</b>\n"
                 f"{' | '.join(details)}\n\n")
        buttons.append(types.InlineKeyboardButton(tl(lang, 'b_dl_n', n=i + 1), callback_data=f"dl_{search['id']}_{start + i}_{user_id}"))
    if not entries:
        text += tl(lang, 'sr_no_match') + "\n\n"
    if buttons:
        markup.row(*buttons)
    if pages > 1:
        def page_button(label, target):
            data = f"srpg_{search['id']}_{target}_{user_id}" if 0 <= target < pages else "noop"
            return types.InlineKeyboardButton(label if data != "noop" else "·", callback_data=data)
        markup.row(page_button("◀️", page - 1),
                   types.InlineKeyboardButton(f"{page + 1}/{pages}", callback_data="noop"),
                   page_button("▶️", page + 1))
    # Keep useful result refinements, but let the search choose providers automatically.
    modes = [('f_all', 'all'), ('f_short', 'short'), ('f_original', 'original')]
    markup.row(*[types.InlineKeyboardButton(("[x] " if search.get('filter', 'all') == mode else "") + tl(lang, label),
                                             callback_data=f"sf_{mode}_{user_id}") for label, mode in modes])
    markup.add(types.InlineKeyboardButton(tl(lang, 'close'), callback_data="back_to_menu"))
    return text + tl(lang, 'tap_number'), markup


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
        entries = search_tracks(query.replace('-', ' ').strip(), SEARCH_LIMIT)
    except Exception as e:
        print(f"[ОШИБКА ПОИСКА] {e}")
        report_error("Поиск треков", e, user_ctx(user, f"Запрос: {query}"))
        safe_edit(tl(lang, 'search_error'), chat_id, msg.message_id)
        return
    if not entries:
        safe_edit(tl(lang, 'not_found'), chat_id, msg.message_id)
        return

    user_search_cache[user.id] = {'id': next(search_counter), 'query': query, 'entries': entries, 'filter': 'all', 'ts': time.time()}
    text, markup = generate_search_message(user.id)
    safe_edit(text, chat_id, msg.message_id, markup)
