"""Избранное: список с кнопками. Нажал на песню и она отправляется (мгновенно, если уже есть в Telegram)."""
import math
import random
import threading
import time

from telebot import types

from config import CAPTION, bot
from database import (clear_favorites, count_favorites, delete_favorite, favorites_all, favorites_page, get_cached_track,
                      get_favorite, get_lang, search_inline_cache, set_favorite_file)
from downloads import run_download
from helpers import clean_metadata, h, safe_edit, short
from sources import search_tracks
from texts import tl
from tracks import register_track

FAV_PAGE = 8


def fav_label(row):
    """Подпись песни: «Исполнитель — Название» (у старых записей берём из текста запроса)."""
    _, query, _, title, performer = row
    return f"{performer} — {title}" if title and performer else (query or "").replace(" - ", " — ")


def favorites_view(user_id, page=0, edit=False):
    lang = get_lang(user_id)
    total = count_favorites(user_id)
    markup = types.InlineKeyboardMarkup()
    if not total:
        markup.add(types.InlineKeyboardButton(tl(lang, 'back'), callback_data="profile_back"))
        return f"{tl(lang, 'favs_title')}\n\n{tl(lang, 'favs_empty')}", markup
    pages = max(1, math.ceil(total / FAV_PAGE))
    page = max(0, min(page, pages - 1))
    rows = favorites_page(user_id, page * FAV_PAGE, FAV_PAGE)
    mode = 1 if edit else 0
    text = tl(lang, 'fv_title', n=total) + "\n" + tl(lang, 'fv_hint_edit' if edit else 'fv_hint')
    for i, row in enumerate(rows):
        number = page * FAV_PAGE + i + 1
        label = short(fav_label(row), 34)
        if edit:
            markup.add(types.InlineKeyboardButton(f"🗑 {number}. {label}", callback_data=f"fv_rm_{row[0]}_{page}"))
        else:
            markup.add(types.InlineKeyboardButton(f"▶️ {number}. {label}", callback_data=f"fv_play_{row[0]}"))
    if pages > 1:
        nav = []
        if page > 0:
            nav.append(types.InlineKeyboardButton("◀️", callback_data=f"fv_open_{page - 1}_{mode}"))
        nav.append(types.InlineKeyboardButton(f"{page + 1}/{pages}", callback_data="noop"))
        if page < pages - 1:
            nav.append(types.InlineKeyboardButton("▶️", callback_data=f"fv_open_{page + 1}_{mode}"))
        markup.row(*nav)
    if edit:
        markup.row(types.InlineKeyboardButton(tl(lang, 'fv_done'), callback_data=f"fv_open_{page}_0"),
                   types.InlineKeyboardButton(tl(lang, 'fv_clear'), callback_data="fv_clearask"))
    else:
        markup.row(types.InlineKeyboardButton(tl(lang, 'fv_page'), callback_data=f"fv_pg_{page}"),
                   types.InlineKeyboardButton(tl(lang, 'fv_shuffle'), callback_data="fv_rand"))
        markup.row(types.InlineKeyboardButton(tl(lang, 'fv_edit'), callback_data=f"fv_open_{page}_1"),
                   types.InlineKeyboardButton(tl(lang, 'm_playlists'), callback_data="pl_list"))
        markup.add(types.InlineKeyboardButton(tl(lang, 'back'), callback_data="profile_back"))
    return text, markup


def _send_known(chat_id, user, fav):
    """Отправка по file_id (мгновенно). False, если Telegram файл не принял."""
    _, query, file_id, title, performer = fav
    try:
        sent = bot.send_audio(chat_id, file_id, caption=CAPTION, timeout=60)
    except Exception as e:
        print(f"[ИЗБРАННОЕ] file_id не подошёл: {e}")
        return False
    audio = getattr(sent, 'audio', None)
    try:                                         # кнопки под песней второстепенны: сбой тут не должен ломать отправку
        register_track(chat_id, user.id, sent, title or getattr(audio, 'title', None) or query,
                       performer or getattr(audio, 'performer', None) or "Unknown")
    except Exception as e:
        print(f"[ИЗБРАННОЕ] кнопки под песней: {e}")
    return True


def play_favorite(chat_id, user, fav_id):
    """Песня из избранного: сначала по сохранённому file_id, потом из кэша бота, потом скачиваем лучший результат поиска."""
    lang = get_lang(user.id)
    fav = get_favorite(fav_id, user.id)
    if not fav:
        bot.send_message(chat_id, tl(lang, 'fv_gone'))
        return False
    if fav[2] and _send_known(chat_id, user, fav):
        return True
    query = (fav[1] or "").replace(" - ", " ").strip()
    for _, file_id, title, performer in search_inline_cache(query, 1):      # такую песню бот уже отправлял
        if _send_known(chat_id, user, (fav[0], fav[1], file_id, title, performer)):
            set_favorite_file(fav[0], file_id, title, performer)
            return True
    status = bot.send_message(chat_id, tl(lang, 'fv_searching', q=h(short(fav[1] or query, 60))), parse_mode='HTML')
    try:
        entries = search_tracks(query)
    except Exception as e:
        print(f"[ИЗБРАННОЕ ПОИСК] {e}")
        entries = []
    if not entries:
        safe_edit(tl(lang, 'fv_not_found'), chat_id, status.message_id)
        return False
    entry = entries[0]
    run_download(chat_id, user, status.message_id, entry)
    cached = get_cached_track(entry['key'])
    if cached:                                                              # запоминаем, чтобы в следующий раз отправить сразу
        title, performer = clean_metadata(entry['title'], entry['uploader'])
        set_favorite_file(fav[0], cached[0], title, performer)
    return True


def _play_many(chat_id, user, fav_ids):
    for fav_id in fav_ids:
        try:
            play_favorite(chat_id, user, fav_id)
        except Exception as e:
            print(f"[ИЗБРАННОЕ] {e}")
        time.sleep(0.6)


def handle_favorites_callback(call, data):
    """Кнопки избранного. True, если кнопка из этого модуля."""
    if not data.startswith("fv_"):
        return False
    user = call.from_user
    lang = get_lang(user.id)
    chat_id, message_id = call.message.chat.id, call.message.message_id
    parts = data.split("_")
    action = parts[1]

    def show(page, edit):
        text, markup = favorites_view(user.id, page, edit)
        safe_edit(text, chat_id, message_id, markup)

    if action == "open":
        show(int(parts[2]), parts[3] == "1")
    elif action == "play":
        threading.Thread(target=play_favorite, args=(chat_id, user, int(parts[2])), daemon=True).start()
    elif action == "rm":
        delete_favorite(int(parts[2]), user.id)
        show(int(parts[3]), True)
    elif action == "pg":
        ids = [row[0] for row in favorites_page(user.id, int(parts[2]) * FAV_PAGE, FAV_PAGE)]
        threading.Thread(target=_play_many, args=(chat_id, user, ids), daemon=True).start()
    elif action == "rand":
        ids = [row[0] for row in favorites_all(user.id)]
        random.shuffle(ids)
        threading.Thread(target=_play_many, args=(chat_id, user, ids[:10]), daemon=True).start()
    elif action == "clearask":
        markup = types.InlineKeyboardMarkup()
        markup.row(types.InlineKeyboardButton(tl(lang, 'pl_yes'), callback_data="fv_clearyes"),
                   types.InlineKeyboardButton(tl(lang, 'pl_no'), callback_data="fv_open_0_1"))
        safe_edit(tl(lang, 'fv_clear_ask', n=count_favorites(user.id)), chat_id, message_id, markup)
    elif action == "clearyes":
        clear_favorites(user.id)
        show(0, False)
    return True
