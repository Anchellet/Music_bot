"""Скачивание плейлиста YouTube/SoundCloud по ссылке: по частям, с лимитом и кнопкой «Остановить»."""
import datetime
import threading
import time
from collections import OrderedDict
import itertools

from telebot import types

from config import (BULK_DAILY_LIMIT, PLAYLIST_CHUNK, PLAYLIST_FETCH_MAX, bot, busy, bulk_jobs)
from database import add_counter, get_counter, get_lang, get_stats
from downloads import handle_link, run_download
from errors import report_error
from helpers import clean_metadata, h, safe_edit, short, write_log
from sources import is_playlist_url, playlist_from_link
from texts import tl
from config import UserError

playlist_cache = OrderedDict()      # (user_id, token) -> {'title', 'entries', 'total'}
_tokens = itertools.count(1)


def _today_key():
    return "bulk_" + datetime.date.today().isoformat()


def bulk_left(user_id):
    return max(0, BULK_DAILY_LIMIT - get_counter(user_id, _today_key()))


def chunk_markup(user_id, token, count, lang, running=False):
    markup = types.InlineKeyboardMarkup()
    if running:
        markup.add(types.InlineKeyboardButton(tl(lang, 'bk_stop'), callback_data=f"bkstop_{user_id}"))
        return markup
    buttons = []
    for start in range(0, count, PLAYLIST_CHUNK):
        end = min(start + PLAYLIST_CHUNK, count)
        buttons.append(types.InlineKeyboardButton(f"{start + 1}–{end}", callback_data=f"bk_{token}_{start}"))
    for i in range(0, len(buttons), 3):
        markup.row(*buttons[i:i + 3])
    return markup


def handle_any_link(message, url):
    """Ссылка на плейлист -> меню частей, любая другая -> обычная загрузка трека."""
    if is_playlist_url(url):
        handle_playlist_link(message, url)
    else:
        handle_link(message, url)


def handle_playlist_link(message, url):
    user = message.from_user
    lang = get_lang(user.id)
    if message.chat.type != 'private':
        bot.reply_to(message, tl(lang, 'bk_private_only'))
        return
    status = bot.reply_to(message, tl(lang, 'bk_reading'))
    write_log(user.username, user.id, "Плейлист по ссылке", url)
    try:
        title, entries, total = playlist_from_link(url, lang)
    except UserError as e:
        safe_edit(str(e), message.chat.id, status.message_id)
        return
    except Exception as e:
        report_error("Плейлист по ссылке", e, f"🔗 {url}")
        safe_edit(tl(lang, 'link_unreadable'), message.chat.id, status.message_id)
        return
    if not entries:
        safe_edit(tl(lang, 'bk_empty'), message.chat.id, status.message_id)
        return
    token = next(_tokens)
    playlist_cache[(user.id, token)] = {'title': title, 'entries': entries, 'total': total}
    while len(playlist_cache) > 100:
        playlist_cache.popitem(last=False)
    more = tl(lang, 'bk_more', shown=len(entries)) if total > len(entries) else ""
    text = tl(lang, 'bk_info', title=h(short(title, 80)), n=total, more=more, chunk=PLAYLIST_CHUNK,
              left=bulk_left(user.id), limit=BULK_DAILY_LIMIT)
    safe_edit(text, message.chat.id, status.message_id, chunk_markup(user.id, token, len(entries), lang))


def bulk_worker(chat_id, user, token, start, control_id, lang):
    job = bulk_jobs[user.id]
    data = playlist_cache.get((user.id, token))
    entries = data['entries'][start:start + PLAYLIST_CHUNK][:job['allowed']]
    ok = 0
    try:
        for i, entry in enumerate(entries, 1):
            if job['cancel'].is_set():
                break
            title, performer = clean_metadata(entry['title'], entry['uploader'])
            safe_edit(tl(lang, 'bk_progress', title=h(short(data['title'], 60)), i=i, n=len(entries),
                         track=h(short(f"{performer} — {title}", 70))),
                      chat_id, control_id, chunk_markup(user.id, token, 0, lang, running=True))
            for _ in range(90):                      # ждём, если человек параллельно качает ещё что-то
                if user.id not in busy:
                    break
                time.sleep(1)
            before = get_stats(user.id)
            status = bot.send_message(chat_id, f"⏳ {h(performer)} — {h(title)}", parse_mode='HTML')
            try:
                run_download(chat_id, user, status.message_id, entry)
            except Exception as e:
                print(f"[ПЛЕЙЛИСТ ТРЕК] {e}")
                report_error("Скачивание плейлиста по ссылке", e, f"🎵 {entry.get('title', '')}")
            add_counter(user.id, _today_key(), 1)
            if get_stats(user.id) > before:
                ok += 1
            time.sleep(1.0)
        key = 'bk_stopped' if job['cancel'].is_set() else 'bk_done'
        safe_edit(tl(lang, key, ok=ok, n=len(entries)), chat_id, control_id,
                  chunk_markup(user.id, token, len(data['entries']), lang))
    finally:
        bulk_jobs.pop(user.id, None)


def handle_bulk_callback(call, data):
    """Кнопки плейлиста по ссылке. True, если кнопка из этого модуля."""
    if not (data.startswith("bk_") or data.startswith("bkstop_")):
        return False
    user = call.from_user
    lang = get_lang(user.id)
    chat_id, message_id = call.message.chat.id, call.message.message_id
    if data.startswith("bkstop_"):
        job = bulk_jobs.get(user.id)
        if job:
            job['cancel'].set()
        return True
    _, token, start = data.split("_")
    token, start = int(token), int(start)
    if (user.id, token) not in playlist_cache:
        bot.send_message(chat_id, tl(lang, 'bk_expired'))
        return True
    if user.id in bulk_jobs:
        bot.send_message(chat_id, tl(lang, 'bk_running'))
        return True
    left = bulk_left(user.id)
    if left <= 0:
        bot.send_message(chat_id, tl(lang, 'bk_limit', limit=BULK_DAILY_LIMIT, left=0))
        return True
    bulk_jobs[user.id] = {'cancel': threading.Event(), 'allowed': left}
    threading.Thread(target=bulk_worker, args=(chat_id, user, token, start, message_id, lang), daemon=True).start()
    return True
