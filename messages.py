"""Обработчик обычных текстовых сообщений и кнопок меню."""
import re
import threading
import time

from achievements import bump
from admin import do_broadcast
from commands import send_help
from config import ADMIN_ID, UserError, admin_states, bot, waiting
from database import add_user, get_global_top, get_lang, rename_playlist
from bulk import handle_any_link
from errors import report_error, user_ctx
from helpers import get_waiting, h, safe_edit, short, too_fast, write_log
from keyboards import get_main_menu, get_more_menu, profile_view
from profile_card import render_profile_card
from playlists import create_and_add, playlist_view, playlists_view
from quiz import show_panel
from search import search_music
from sources import LINK_RE
from suggestions import send_suggestions
from texts import MENU_LOOKUP, tl
from tracks import apply_track_edit, get_track


@bot.message_handler(content_types=['text'])
def handle_text(message):
    if message.chat.type != 'private':
        return   # в группах бот не реагирует на обычные сообщения, только на /song
    text = (message.text or "").strip()
    if not text or text.startswith('/'):
        return
    user = message.from_user
    user_id = user.id
    add_user(user_id, user.username, user.language_code)
    lang = get_lang(user_id)

    # Кнопка меню (на любом языке) всегда отменяет незаконченные действия
    action = MENU_LOOKUP.get(text)
    if action:
        waiting.pop(user_id, None)
        admin_states.pop(user_id, None)

    if action == 'm_more':
        bot.send_message(message.chat.id, tl(lang, 'm_more'), reply_markup=get_more_menu(user_id))
        return
    if action == 'm_menu':
        bot.send_message(message.chat.id, tl(lang, 'm_menu'), reply_markup=get_main_menu(user_id))
        return
    if action == 'm_search':
        bot.reply_to(message, tl(lang, 'tip_search'))
        return
    if action == 'm_shazam':
        bot.reply_to(message, tl(lang, 'tip_shazam'))
        return
    if action == 'm_edit':
        waiting[user_id] = {'action': 'edit_audio', 'msg_id': 0, 'ts': time.time()}
        bot.reply_to(message, tl(lang, 'edit_intro'), parse_mode='HTML')
        return
    if action == 'm_playlists':
        pl_text, markup = playlists_view(user_id)
        bot.send_message(message.chat.id, pl_text, parse_mode='HTML', reply_markup=markup)
        return
    if action == 'm_suggest':
        threading.Thread(target=send_suggestions, args=(message.chat.id, user), daemon=True).start()
        return
    if action == 'm_quiz':
        show_panel(message.chat.id, user)
        return
    if action == 'm_profile':
        profile_text, markup = profile_view(user_id)
        try:
            bot.send_photo(message.chat.id, render_profile_card(user_id))
        except Exception as e:
            print(f"[PROFILE CARD] {e}")
            report_error("Profile card", e, user_ctx(user))
        bot.send_message(message.chat.id, profile_text, parse_mode='HTML', reply_markup=markup)
        return
    if action == 'm_top':
        top = get_global_top()
        if top:
            medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"]
            lines = [f"{medals[i]} {h(short(item[0] or 'Unknown', 60))} — {item[1]}" for i, item in enumerate(top)]
            bot.send_message(message.chat.id, tl(lang, 'top_title') + "\n\n" + "\n".join(lines), parse_mode='HTML')
        else:
            bot.send_message(message.chat.id, tl(lang, 'top_empty'))
        return
    if action == 'm_help':
        send_help(message.chat.id, user_id)
        return

    # Рассылка от админа
    if user_id == ADMIN_ID and admin_states.get(user_id) == 'waiting_broadcast':
        admin_states.pop(user_id, None)
        status = bot.reply_to(message, "📤 <b>Начинаю рассылку…</b>", parse_mode='HTML')
        threading.Thread(target=do_broadcast, args=(message.chat.id, status.message_id, text), daemon=True).start()
        return

    # Название нового плейлиста
    state = get_waiting(user_id)
    if state and state['action'] == 'pl_name':
        waiting.pop(user_id, None)
        name = re.sub(r'\s+', ' ', text).strip()[:40]
        if name:
            track = get_track(user_id, state['msg_id']) if state.get('msg_id') else None
            create_and_add(message.chat.id, user_id, name, track)
        return

    # Новое название плейлиста
    state = get_waiting(user_id)
    if state and state['action'] == 'pl_rename':
        waiting.pop(user_id, None)
        name = re.sub(r'\s+', ' ', text).strip()[:40]
        if name and rename_playlist(user_id, state['pid'], name):
            bot.send_message(message.chat.id, tl(lang, 'pl_renamed', name=h(name)), parse_mode='HTML')
            view_text, markup = playlist_view(user_id, state['pid'], 0)
            bot.send_message(message.chat.id, view_text, parse_mode='HTML', reply_markup=markup)
        return

    # Новое название / автор для трека
    state = get_waiting(user_id)
    if state and state['action'] in ('title', 'artist'):
        waiting.pop(user_id, None)
        status = bot.reply_to(message, tl(lang, 'ed_updating'))
        try:
            if state['action'] == 'title':
                apply_track_edit(message.chat.id, user_id, state['msg_id'], title=text)
            else:
                apply_track_edit(message.chat.id, user_id, state['msg_id'], performer=text)
            bot.edit_message_text(tl(lang, 'ed_done'), message.chat.id, status.message_id)
            write_log(user.username, user_id, "Редактор", text, "Данные изменены")
            bump(user_id, 'edits', message.chat.id)
        except UserError as e:
            safe_edit(str(e), message.chat.id, status.message_id)
        except Exception as e:
            print(f"[ОШИБКА РЕДАКТОРА] {e}")
            report_error("Редактор названий", e, user_ctx(user))
            safe_edit(tl(lang, 'ed_fail'), message.chat.id, status.message_id)
        return
    if state and state['action'] == 'edit_audio':
        bot.reply_to(message, tl(lang, 'ed_wait_audio'))
        return
    waiting.pop(user_id, None)

    if too_fast(user_id):
        bot.reply_to(message, tl(lang, 'flood'))
        return

    match = LINK_RE.search(text)
    if match:
        handle_any_link(message, match.group(0))
        return

    search_music(message, text[:150], search_type="Текст")
