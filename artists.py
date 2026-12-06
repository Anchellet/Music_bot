"""Информация об исполнителях (Deezer), подписки на новинки."""
import datetime
import itertools
import re
import threading
import time
from collections import OrderedDict

import requests
from telebot import types

from config import RELEASE_CHECK_EVERY, bot
from database import db, get_lang
from errors import report_error, user_ctx
from helpers import _clean_for_lyrics, _norm, h, short
from texts import tl


HTTP_HEADERS = {'User-Agent': 'MusicTelegramBot/1.3'}


api_cache = {}       # ключ -> (время, значение)


def cached_call(key, ttl, fn):
    item = api_cache.get(key)
    if item and time.time() - item[0] < ttl:
        return item[1]
    value = fn()
    if len(api_cache) > 300:                        # выбрасываем самые старые записи, а не весь кэш сразу
        for old in sorted(api_cache, key=lambda k: api_cache[k][0])[:100]:
            api_cache.pop(old, None)
    api_cache[key] = (time.time(), value)
    return value


_deezer_gate = threading.Lock()
_deezer_last = [0.0]
DEEZER_MIN_GAP = 0.13           # у Deezer лимит около 50 запросов за 5 секунд: держим не больше ~7 в секунду


def deezer(path, **params):
    with _deezer_gate:
        wait = DEEZER_MIN_GAP - (time.time() - _deezer_last[0])
        if wait > 0:
            time.sleep(wait)
        _deezer_last[0] = time.time()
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
    while len(pick_cache) > 300:
        pick_cache.popitem(last=False)
    return token


def pick_rows(user_id, token, count):
    """Кнопки ⬇️ 1…N, по пять в ряд."""
    buttons = [types.InlineKeyboardButton(f"⬇️ {i + 1}", callback_data=f"pk_{token}_{i}") for i in range(count)]
    return [buttons[i:i + 5] for i in range(0, len(buttons), 5)]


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
