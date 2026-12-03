"""Предложения «что послушать» по прошлым поискам."""
import random
from collections import Counter

from telebot import types

from artists import artist_of_query, artist_related, artist_top, find_artist, first_artist, make_pick, pick_rows
from config import bot, pool
from database import db, get_global_top, get_lang
from errors import report_error, user_ctx
from helpers import _norm, h, safe_edit, short
from texts import tl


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
