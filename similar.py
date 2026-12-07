"""Кнопка «🔮 Похожие» под треком: другие хиты исполнителя и песни похожих исполнителей."""
from telebot import types

from artists import artist_related, artist_top, find_artist, make_pick, pick_rows
from config import bot, pool
from database import db, get_lang
from errors import report_error, user_ctx
from helpers import _norm, h, safe_edit, short
from texts import tl


def build_similar(user_id, performer, title):
    """[(подпись, запрос)]: сначала другие хиты исполнителя, затем песни похожих исполнителей. Уже скачанное пропускаем."""
    artist = find_artist(performer)
    if not artist:
        return []
    known = {_norm(r[0]) for r in db("SELECT query FROM history WHERE user_id = ? ORDER BY id DESC LIMIT 400",
                                     (user_id,), "all") if r[0]}
    current = _norm(title)
    items, seen = [], set()

    def take(tracks, count):
        added = 0
        for track in tracks:
            name = (track.get('artist') or {}).get('name', '')
            song = track.get('title', '')
            norm = _norm(f"{name} - {song}")
            if not name or not song or norm in known or norm in seen or _norm(song) == current:
                continue
            seen.add(norm)
            items.append((f"{name} — {song}", f"{name} {song}"))
            added += 1
            if added >= count:
                break

    take(artist_top(artist['id'], 10), 3)
    related = [r for r in artist_related(artist['id'], 8) if r.get('id')][:5]

    def fetch(artist_id):
        try:
            return artist_top(artist_id, 5)
        except Exception as e:
            print(f"[ПОХОЖИЕ ТОП] {e}")
            return []

    for tracks in pool.map(fetch, [r['id'] for r in related]):
        take(tracks, 2)
    return items[:10]


def send_similar(chat_id, user, track):
    lang = get_lang(user.id)
    status = bot.send_message(chat_id, tl(lang, 'sim_wait'))
    label = f"{track['performer']} — {track['title']}"
    try:
        items = build_similar(user.id, track['performer'], track['title'])
    except Exception as e:
        print(f"[ПОХОЖИЕ] {e}")
        report_error("Похожие треки (Deezer)", e, user_ctx(user, f"Трек: {label}"))
        safe_edit(tl(lang, 'ar_unavailable'), chat_id, status.message_id)
        return
    if not items:
        safe_edit(tl(lang, 'sim_none'), chat_id, status.message_id)
        return
    lines = "\n".join(f"{i + 1}. {h(short(item_label, 60))}" for i, (item_label, _) in enumerate(items))
    text = tl(lang, 'sim_title', track=h(short(label, 60)), items=lines)
    markup = types.InlineKeyboardMarkup()
    for row in pick_rows(user.id, make_pick(user.id, items), len(items)):
        markup.row(*row)
    safe_edit(text, chat_id, status.message_id, markup)
