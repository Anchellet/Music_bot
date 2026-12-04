"""Плейлисты (личные и общий плейлист группы)."""
import time

from telebot import types

from achievements import check_achievements
from config import ADMIN_ID, CAPTION, MAX_PLAYLISTS, MAX_PLAYLIST_TRACKS, PLAYLIST_PAGE, bot
from database import add_track_to_playlist, create_playlist, get_lang, pl_row, playlist_tracks, user_playlists
from helpers import h, short
from texts import tl
from tracks import register_track


def is_chat_admin(chat_id, user_id):
    if user_id == ADMIN_ID:
        return True
    try:
        return bot.get_chat_member(chat_id, user_id).status in ('administrator', 'creator')
    except Exception:
        return False


def pl_can_view(user_id, chat_id, pl):
    if pl['chat_id'] is None:
        return user_id == pl['owner_id']
    return chat_id == pl['chat_id']


def pl_can_remove(user_id, chat_id, pl, added_by):
    if pl['chat_id'] is None:
        return user_id == pl['owner_id']
    return user_id == added_by or is_chat_admin(chat_id, user_id)


def playlists_view(user_id):
    lang = get_lang(user_id)
    rows = user_playlists(user_id)
    text = tl(lang, 'pl_title') + ("" if rows else "\n\n" + tl(lang, 'pl_empty'))
    markup = types.InlineKeyboardMarkup(row_width=1)
    for pid, name, count in rows:
        markup.add(types.InlineKeyboardButton(f"🎼 {short(name, 30)} ({count})", callback_data=f"pl_open_{pid}_0"))
    markup.add(types.InlineKeyboardButton(tl(lang, 'pl_new'), callback_data="pl_new"))
    return text, markup


def playlist_view(user_id, pid, page=0):
    lang = get_lang(user_id)
    pl = pl_row(pid)
    if not pl:
        return tl(lang, 'pl_gone'), None
    tracks = playlist_tracks(pid)
    group = pl['chat_id'] is not None
    pages = max(1, (len(tracks) + PLAYLIST_PAGE - 1) // PLAYLIST_PAGE)
    page = max(0, min(page, pages - 1))
    chunk = tracks[page * PLAYLIST_PAGE:(page + 1) * PLAYLIST_PAGE]
    head = tl(lang, 'gpl_title', n=len(tracks)) if group else tl(lang, 'pl_view_hdr', name=h(pl['name']), n=len(tracks))
    if chunk:
        body = "\n".join(f"{page * PLAYLIST_PAGE + i + 1}. {h(short(f'{t[3]} — {t[2]}', 60))}" for i, t in enumerate(chunk))
    else:
        body = tl(lang, 'gpl_empty' if group else 'pl_view_empty')
    markup = types.InlineKeyboardMarkup()
    for i, t in enumerate(chunk):
        markup.row(types.InlineKeyboardButton(f"▶️ {page * PLAYLIST_PAGE + i + 1}. {short(f'{t[3]} — {t[2]}', 22)}",
                                              callback_data=f"pl_play_{pid}_{t[0]}"),
                   types.InlineKeyboardButton("📨", switch_inline_query=f"t{t[0]}"),
                   types.InlineKeyboardButton("❌", callback_data=f"pl_rm_{pid}_{t[0]}"))
    if pages > 1:
        nav = []
        if page > 0:
            nav.append(types.InlineKeyboardButton("◀️", callback_data=f"pl_open_{pid}_{page - 1}"))
        nav.append(types.InlineKeyboardButton(f"{page + 1}/{pages}", callback_data="noop"))
        if page < pages - 1:
            nav.append(types.InlineKeyboardButton("▶️", callback_data=f"pl_open_{pid}_{page + 1}"))
        markup.row(*nav)
    if tracks:
        markup.add(types.InlineKeyboardButton(tl(lang, 'pl_send_all'), callback_data=f"pl_all_{pid}"))
    if not group:
        markup.add(types.InlineKeyboardButton(tl(lang, 'pl_delete'), callback_data=f"pl_delask_{pid}"))
        markup.add(types.InlineKeyboardButton(tl(lang, 'pl_to_list'), callback_data="pl_list"))
    return f"{head}\n\n{body}", markup


def add_track_result_text(lang, result, name, count=MAX_PLAYLIST_TRACKS):
    if result == 'ok':
        return tl(lang, 'pl_added', name=h(name))
    if result == 'dup':
        return tl(lang, 'pl_dup', name=h(name))
    return tl(lang, 'pl_full', n=count)


def create_and_add(chat_id, user_id, name, track):
    """Создаёт плейлист, при необходимости сразу кладёт в него трек."""
    lang = get_lang(user_id)
    pid = create_playlist(user_id, name)
    if pid is None:
        bot.send_message(chat_id, tl(lang, 'pl_limit', n=MAX_PLAYLISTS))
        return None
    bot.send_message(chat_id, tl(lang, 'pl_created', name=h(name[:40])), parse_mode='HTML')
    if track:
        result = add_track_to_playlist(pid, track['file_id'], track['title'], track['performer'], user_id)
        bot.send_message(chat_id, add_track_result_text(lang, result, name[:40]), parse_mode='HTML')
    check_achievements(user_id, chat_id)
    return pid


def send_playlist_tracks(chat_id, user, pid, limit=10):
    for _, file_id, title, performer, _ in playlist_tracks(pid)[:limit]:
        try:
            sent = bot.send_audio(chat_id, file_id, caption=CAPTION, timeout=60)
            register_track(chat_id, user.id, sent, title, performer)
        except Exception as e:
            print(f"[ПЛЕЙЛИСТ ОТПРАВКА] {e}")
        time.sleep(0.5)
