"""Обработчик нажатий на inline-кнопки."""
import os
import threading
import time

from telebot import types

from achievements import achievements_view, bump, check_achievements
from admin import admin_markup, admin_text, refs_text
from backup import handle_restore_callback, send_backup
from bulk import handle_bulk_callback
from artists import pick_cache, show_artist, subs_view, toggle_subscription
from config import ADMIN_ID, CAPTION, LOG_FILE, admin_states, bot, user_search_cache, waiting
from database import add_to_favorites, add_track_to_playlist, backup_db_copy, clear_favorites, db, get_favorites, get_history, get_lang, group_playlist, pl_row, set_lang, user_playlists
from downloads import cancel_download, run_download
from errors import report_error, user_ctx
from helpers import apply_user_commands, h, safe_edit, short, tail_log
from keyboards import back_to_profile_markup, get_main_menu, lang_markup, profile_view
from lyrics import get_lyrics
from favorites import favorites_view, handle_favorites_callback
from playlists import (add_track_result_text, create_and_add, open_markup, pl_can_remove, pl_can_view, playlist_page_tracks,
                       playlist_view, playlists_view, send_playlist_tracks)
from search import filtered_entries, generate_search_message, search_music
from suggestions import send_suggestions
from texts import DEFAULT_LANG, TEXTS, tl
from quiz import handle_quiz_callback
from duels import handle_duel_callback
from recap import handle_recap_callback
from similar import send_similar
from stats import handle_stats_callback, send_stats
from profile_card import profile_theme_view, render_profile_card, set_card_theme
from tracks import get_track, register_track


def handle_feature_callback(call, data):
    """Обрабатывает кнопки плейлистов, исполнителей, подписок, подборок, достижений и языка.
    Возвращает True, если кнопка была из этих функций."""
    user = call.from_user
    user_id = user.id
    chat_id = call.message.chat.id
    message_id = call.message.message_id
    lang = get_lang(user_id)

    if data == "noop":
        return True

    # --- язык ---
    if data == "lang_menu":
        safe_edit(tl(lang, 'lang_title'), chat_id, message_id, lang_markup())
        return True
    if data.startswith("setlang_"):
        new_lang = data.split("_", 1)[1]
        if new_lang in TEXTS:
            set_lang(user_id, new_lang)
            apply_user_commands(chat_id, new_lang)
            bot.send_message(chat_id, tl(new_lang, 'lang_set'), reply_markup=get_main_menu(user_id))
        return True

    # --- достижения, подписки ---
    if data == "ach":
        text, markup = achievements_view(user_id)
        safe_edit(text, chat_id, message_id, markup)
        return True
    if data == "subs":
        text, markup = subs_view(user_id)
        safe_edit(text, chat_id, message_id, markup)
        return True
    if data.startswith("unsub_"):
        db("DELETE FROM subscriptions WHERE user_id = ? AND artist_id = ?", (user_id, int(data.split("_")[1])))
        text, markup = subs_view(user_id)
        safe_edit(text, chat_id, message_id, markup)
        return True
    if data.startswith("sub_"):
        toggle_subscription(call, int(data.split("_")[1]))
        return True

    # --- списки «нажми на номер» (артист, подборка, новинка) ---
    if data.startswith("pk_"):
        _, token, index = data.split("_")
        entry = pick_cache.get((user_id, int(token)))
        if not entry or int(index) >= len(entry['items']):
            bot.send_message(chat_id, tl(lang, 'expired_search'))
            return True
        label, query = entry['items'][int(index)]
        threading.Thread(target=search_music, args=(call.message, query),
                         kwargs={'search_type': "Подборка", 'user': user}, daemon=True).start()
        return True
    if data in ("sg_refresh",):
        threading.Thread(target=send_suggestions, args=(chat_id, user, message_id, True), daemon=True).start()
        return True

    # --- похожие треки ---
    if data.startswith("sim_"):
        _, req_user, msg_id = data.split("_")
        if str(user_id) != req_user:
            return True
        track = get_track(user_id, int(msg_id))
        if not track:
            bot.send_message(chat_id, tl(lang, 'expired_track'))
            return True
        threading.Thread(target=send_similar, args=(chat_id, user, track), daemon=True).start()
        return True

    # --- информация об исполнителе из меню трека ---
    if data.startswith("about_"):
        _, req_user, msg_id = data.split("_")
        if str(user_id) != req_user:
            return True
        track = get_track(user_id, int(msg_id))
        if not track:
            bot.send_message(chat_id, tl(lang, 'expired_track'))
            return True
        threading.Thread(target=show_artist, args=(chat_id, user, track['performer']), daemon=True).start()
        return True

    # --- добавление трека в плейлист ---
    if data.startswith(("pladd_", "gpladd_", "plnew_", "plto_")):
        parts = data.split("_")
        kind = parts[0]
        if kind in ("pladd", "gpladd") and str(user_id) != parts[1]:
            return True
        msg_id = int(parts[-1])
        track = get_track(user_id, msg_id)
        if not track:
            bot.send_message(chat_id, tl(lang, 'expired_track'))
            return True
        if kind == "gpladd":
            if chat_id > 0:
                return True
            pid = group_playlist(chat_id, user_id)
            result = add_track_to_playlist(pid, track['file_id'], track['title'], track['performer'], user_id)
            bot.send_message(chat_id, add_track_result_text(lang, result, tl(lang, 'gpl_name')), parse_mode='HTML',
                             reply_markup=open_markup(lang, pid))
        elif kind == "pladd":
            rows = user_playlists(user_id)
            if not rows:
                create_and_add(chat_id, user_id, tl(lang, 'pl_default_name'), track)
            else:
                markup = types.InlineKeyboardMarkup(row_width=1)
                for pid, name, count in rows:
                    markup.add(types.InlineKeyboardButton(f"🎼 {short(name, 30)} ({count})", callback_data=f"plto_{pid}_{msg_id}"))
                markup.add(types.InlineKeyboardButton(tl(lang, 'pl_new'), callback_data=f"plnew_{msg_id}"))
                bot.send_message(chat_id, tl(lang, 'pl_pick'), reply_markup=markup)
        elif kind == "plto":
            pid = int(parts[1])
            pl = pl_row(pid)
            if not pl or pl['owner_id'] != user_id or pl['chat_id'] is not None:
                bot.send_message(chat_id, tl(lang, 'pl_not_yours'))
                return True
            result = add_track_to_playlist(pid, track['file_id'], track['title'], track['performer'], user_id)
            bot.send_message(chat_id, add_track_result_text(lang, result, pl['name']), parse_mode='HTML',
                             reply_markup=open_markup(lang, pid))
            if result == 'ok':
                check_achievements(user_id, chat_id)
        else:   # plnew
            waiting[user_id] = {'action': 'pl_name', 'msg_id': msg_id, 'ts': time.time()}
            bot.send_message(chat_id, tl(lang, 'pl_ask_name'))
        return True

    # --- просмотр и управление плейлистами ---
    if data == "pl_list":
        text, markup = playlists_view(user_id)
        safe_edit(text, chat_id, message_id, markup)
        return True
    if data == "pl_new":
        waiting[user_id] = {'action': 'pl_name', 'msg_id': 0, 'ts': time.time()}
        bot.send_message(chat_id, tl(lang, 'pl_ask_name'))
        return True
    if data.startswith("pl_"):
        parts = data.split("_")
        action, pid = parts[1], int(parts[2])
        pl = pl_row(pid)
        if not pl:
            bot.send_message(chat_id, tl(lang, 'pl_gone'))
            return True
        if not pl_can_view(user_id, chat_id, pl):
            bot.send_message(chat_id, tl(lang, 'pl_not_yours'))
            return True
        if action in ("open", "edit"):
            text, markup = playlist_view(user_id, pid, int(parts[3]), edit=(action == "edit"))
            safe_edit(text, chat_id, message_id, markup)
        elif action == "play":
            row = db("SELECT file_id, title, performer FROM playlist_tracks WHERE id = ? AND playlist_id = ?",
                     (int(parts[3]), pid), "one")
            if row:
                try:
                    sent = bot.send_audio(chat_id, row[0], caption=CAPTION, timeout=60)
                    register_track(chat_id, user_id, sent, row[1], row[2])
                except Exception as e:
                    print(f"[ПЛЕЙЛИСТ ТРЕК] {e}")
                    report_error("Отправка трека из плейлиста", e, user_ctx(user))
        elif action == "rm":
            tid = int(parts[3])
            page = int(parts[4]) if len(parts) > 4 else 0           # старые кнопки были без номера страницы
            row = db("SELECT added_by FROM playlist_tracks WHERE id = ? AND playlist_id = ?", (tid, pid), "one")
            if row and pl_can_remove(user_id, chat_id, pl, row[0]):
                db("DELETE FROM playlist_tracks WHERE id = ?", (tid,))
                text, markup = playlist_view(user_id, pid, page, edit=True)
                safe_edit(text, chat_id, message_id, markup)
            elif row:
                bot.send_message(chat_id, tl(lang, 'pl_no_rights'))
        elif action == "pg":
            tracks = playlist_page_tracks(pid, int(parts[3]))
            threading.Thread(target=send_playlist_tracks, args=(chat_id, user, pid), kwargs={'tracks': tracks}, daemon=True).start()
        elif action == "all":
            threading.Thread(target=send_playlist_tracks, args=(chat_id, user, pid), daemon=True).start()
        elif action == "shuf":
            threading.Thread(target=send_playlist_tracks, args=(chat_id, user, pid), kwargs={'limit': 10, 'shuffle': True},
                             daemon=True).start()
        elif action == "ren" and pl['chat_id'] is None:
            waiting[user_id] = {'action': 'pl_rename', 'pid': pid, 'ts': time.time()}
            bot.send_message(chat_id, tl(lang, 'pl_ask_rename'))
        elif action == "delask" and pl['chat_id'] is None:
            markup = types.InlineKeyboardMarkup()
            markup.row(types.InlineKeyboardButton(tl(lang, 'pl_yes'), callback_data=f"pl_delyes_{pid}"),
                       types.InlineKeyboardButton(tl(lang, 'pl_no'), callback_data=f"pl_open_{pid}_0"))
            safe_edit(tl(lang, 'pl_delete_ask', name=h(pl['name'])), chat_id, message_id, markup)
        elif action == "delyes" and pl['chat_id'] is None:
            db("DELETE FROM playlist_tracks WHERE playlist_id = ?", (pid,))
            db("DELETE FROM playlists WHERE id = ?", (pid,))
            text, markup = playlists_view(user_id)
            safe_edit(tl(lang, 'pl_deleted') + "\n\n" + text, chat_id, message_id, markup)
        return True
    return False


def send_lyrics(chat_id, reply_to_message, data, user_id=None):
    lang = get_lang(user_id) if user_id else DEFAULT_LANG
    bot.send_chat_action(chat_id, 'typing')
    lyrics, error = get_lyrics(data['performer'], data['title'], lang)
    if lyrics:
        bot.send_message(chat_id, f"📜 <b>{h(data['performer'])} — {h(data['title'])}</b>\n\n{h(lyrics)}",
                         parse_mode='HTML', reply_to_message_id=reply_to_message.message_id)
        if user_id:
            bump(user_id, 'lyrics', chat_id)
    else:
        bot.send_message(chat_id, tl(lang, error))


@bot.callback_query_handler(func=lambda call: True)
def callback_inline(call):
    if call.data and call.data.startswith(("qz_", "qzdl_", "qs_", "qv_")):
        # викторина сама отвечает на нажатие, чтобы показать подсказку («Верно!», «Не то»)
        try:
            handle_quiz_callback(call, call.data)
        except Exception as e:
            print(f"[ВИКТОРИНА КНОПКА] {e}")
            report_error("Викторина: кнопка", e, user_ctx(call.from_user))
        return
    if call.data and call.data.startswith("du_"):
        # дуэли сами отвечают на нажатие (подсказки «Верно!», «Не то»)
        try:
            handle_duel_callback(call, call.data)
        except Exception as e:
            print(f"[ДУЭЛЬ КНОПКА] {e}")
            report_error("Дуэль: кнопка", e, user_ctx(call.from_user))
        return
    if call.data == "inline_wait":
        try:
            bot.answer_callback_query(call.id, "⏳ Трек загружается, подожди немного")
        except Exception:
            pass
        return
    try:
        bot.answer_callback_query(call.id)
    except Exception:
        pass
    if call.message is None:  # кнопки внутри инлайн-сообщений
        return
    user_id = call.from_user.id
    chat_id = call.message.chat.id
    message_id = call.message.message_id
    data = call.data or ""
    lang = get_lang(user_id)

    try:
        # --- плейлист по ссылке, статистика, восстановление базы ---
        if (handle_favorites_callback(call, data) or handle_bulk_callback(call, data) or handle_stats_callback(call, data)
                or handle_restore_callback(call, data) or handle_recap_callback(call, data)):
            return

        # --- плейлисты, исполнители, подписки, подборки, достижения, язык ---
        if not data.startswith("admin_") and handle_feature_callback(call, data):
            return

        # --- админка ---
        if data.startswith("admin_"):
            if user_id != ADMIN_ID:
                return
            if data == "admin_broadcast":
                admin_states[user_id] = 'waiting_broadcast'
                bot.send_message(chat_id, "📢 Отправь текст рассылки одним сообщением (или /cancel).")
            elif data == "admin_stats":
                safe_edit(admin_text(), chat_id, message_id, admin_markup())
            elif data == "admin_links":
                bot.send_message(chat_id, refs_text(), parse_mode='HTML')
            elif data == "admin_fullstats":
                send_stats(chat_id, 14)
            elif data == "admin_backupnow":
                threading.Thread(target=send_backup, args=("вручную",), daemon=True).start()
            elif data == "admin_logs":
                lines = tail_log(15)
                body = "\n".join(lines) if lines else "Пока пусто."
                bot.send_message(chat_id, f"📋 <b>Последние действия</b>\n\n<pre>{h(body)[-3800:]}</pre>", parse_mode='HTML')
            elif data == "admin_backup":
                path = backup_db_copy()
                with open(path, 'rb') as f:
                    bot.send_document(chat_id, f, visible_file_name="music_bot.db", caption="💾 Копия базы данных")
            elif data == "admin_logfile":
                if os.path.exists(LOG_FILE):
                    with open(LOG_FILE, 'rb') as f:
                        bot.send_document(chat_id, f, caption="📄 Файл логов")
                else:
                    bot.send_message(chat_id, "Файл логов пока не создан.")
            return

        # --- поиск и загрузка ---
        if data.startswith("sf_"):
            _, mode, owner = data.split("_", 2)
            if owner != str(user_id):
                return
            search = user_search_cache.get(user_id)
            if not search:
                bot.answer_callback_query(call.id, tl(lang, 'expired_search'))
                return
            search['filter'] = mode
            search['page'] = 0
            text, markup = generate_search_message(user_id)
            safe_edit(text, chat_id, message_id, markup)
            bot.answer_callback_query(call.id)
            return
        if data.startswith("srpg_"):
            _, search_id, page, owner = data.split("_")
            if owner != str(user_id):
                return
            search = user_search_cache.get(user_id)
            if not search or search['id'] != int(search_id):
                bot.send_message(chat_id, tl(lang, 'expired_search'))
                return
            search['page'] = int(page)
            text, markup = generate_search_message(user_id)
            safe_edit(text, chat_id, message_id, markup)
            return
        if data == "dl_cancel":
            cancelled = cancel_download(user_id)
            bot.answer_callback_query(call.id, tl(lang, 'dl_cancelling') if cancelled else tl(lang, 'dl_no_active'))
            return
        if data.startswith("dl_"):
            parts = data.split("_")
            if len(parts) != 4:  # кнопки от старых версий
                bot.send_message(chat_id, tl(lang, 'expired_search'))
                return
            _, search_id, index, req_user_id = parts
            if str(user_id) != req_user_id:
                return
            search = user_search_cache.get(user_id)
            if not search or search['id'] != int(search_id) or int(index) >= len(filtered_entries(search)):
                bot.send_message(chat_id, tl(lang, 'expired_search'))
                return
            entry = filtered_entries(search)[int(index)]
            threading.Thread(target=run_download, args=(chat_id, call.from_user, message_id, entry), daemon=True).start()
            return

        if data.startswith("back_search_"):
            if str(user_id) != data.split("_")[2]:
                return
            text, markup = generate_search_message(user_id)
            if text:
                bot.send_message(chat_id, text, parse_mode='HTML', reply_markup=markup)
            else:
                bot.send_message(chat_id, tl(lang, 'expired_search'))
            return

        if data == "back_to_menu":
            bot.delete_message(chat_id, message_id)
            return

        # --- действия с треком ---
        if data.startswith(("lyrics_", "ed_", "fav_track_")):
            parts = data.split("_")
            req_user_id, msg_id = parts[-2], int(parts[-1])
            if str(user_id) != req_user_id:
                return
            track = get_track(user_id, msg_id)
            if not track:
                bot.send_message(chat_id, tl(lang, 'expired_track'))
                return

            if parts[0] == "lyrics":
                send_lyrics(chat_id, call.message, track, user_id)
            elif parts[0] == "fav":
                added = add_to_favorites(user_id, f"{track['performer']} - {track['title']}",
                                         track.get('file_id'), track['title'], track['performer'])
                bot.send_message(chat_id, tl(lang, 'fav_added' if added else 'fav_exists'))
            else:
                action = parts[1]
                prompts = {"title": tl(lang, 'ed_title'), "artist": tl(lang, 'ed_artist'), "cover": tl(lang, 'ed_cover')}
                waiting[user_id] = {'action': action, 'msg_id': msg_id, 'ts': time.time()}
                bot.send_message(chat_id, prompts[action])
            return

        # --- профиль ---
        if data == "profile_card_theme":
            text, markup = profile_theme_view(user_id)
            safe_edit(text, chat_id, message_id, markup)
            bot.answer_callback_query(call.id)
        elif data.startswith("profile_theme_"):
            theme = data.rsplit("_", 1)[-1]
            if not set_card_theme(user_id, theme):
                bot.answer_callback_query(call.id, tl(lang, 'card_unknown'))
                return
            text, markup = profile_theme_view(user_id)
            safe_edit(text, chat_id, message_id, markup)
            bot.answer_callback_query(call.id)
            bot.send_photo(chat_id, render_profile_card(user_id), reply_to_message_id=message_id)
        elif data == "profile_card":
            card = render_profile_card(user_id)
            bot.send_photo(chat_id, card, reply_to_message_id=message_id)
            bot.answer_callback_query(call.id)
        elif data == "profile_back":
            text, markup = profile_view(user_id)
            safe_edit(text, chat_id, message_id, markup)
        elif data == "history":
            history = get_history(user_id)
            body = "\n".join(f"• {h(short(item or 'Unknown', 80))}" for item in history) if history else tl(lang, 'empty')
            safe_edit(f"{tl(lang, 'history_title')}\n\n{body}", chat_id, message_id, back_to_profile_markup(user_id=user_id))
        elif data == "show_favorites":
            text, markup = favorites_view(user_id, 0, False)
            safe_edit(text, chat_id, message_id, markup)
        elif data == "clear_favorites":
            text, markup = favorites_view(user_id, 0, True)
            safe_edit(text, chat_id, message_id, markup)
    except Exception as e:
        print(f"[CALLBACK] {data}: {e}")
        report_error(f"Кнопка {data[:30]}", e, user_ctx(call.from_user))
