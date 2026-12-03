"""Shazam, редактор треков, голосовые, документы и обложки."""
import os
import shutil
import threading
from io import BytesIO

import requests

from achievements import bump
from config import AUDD_API_TOKEN, CAPTION, UserError, bot, waiting
from database import add_user, get_lang, tr
from errors import report_error, user_ctx
from helpers import clean_metadata, get_waiting, h, make_temp_dir, safe_edit, too_fast, trim_audio, write_log
from search import search_music
from texts import tl
from tracks import apply_track_edit, register_track, send_audio_safe


def process_shazam(file_path, message):
    chat_id = message.chat.id
    bot.send_chat_action(chat_id, 'typing')
    lang = get_lang(message.from_user.id)
    msg = bot.reply_to(message, tl(lang, 'sh_listening'), parse_mode='HTML')
    sample = file_path
    try:
        if not AUDD_API_TOKEN:
            safe_edit(tl(lang, 'sh_unavailable'), chat_id, msg.message_id)
            return
        sample = trim_audio(file_path)
        with open(sample, 'rb') as f:
            response = requests.post('https://api.audd.io/', data={'api_token': AUDD_API_TOKEN},
                                     files={'file': f}, timeout=30).json()

        result = response.get('result') if response.get('status') == 'success' else None
        if result and result.get('artist') and result.get('title'):
            artist, title = result['artist'], result['title']
            safe_edit(tl(lang, 'sh_found', artist=h(artist), title=h(title)), chat_id, msg.message_id)
            write_log(message.from_user.username, message.from_user.id, "Shazam", f"{artist} {title}")
            bump(message.from_user.id, 'shazam')
            search_music(message, f"{artist} {title}", search_type="Shazam", status_msg=msg)
            return

        if response.get('status') == 'error':
            print(f"[SHAZAM] {response.get('error')}")
        safe_edit(tl(lang, 'sh_not_found'), chat_id, msg.message_id)
    except Exception as e:
        print(f"[ОШИБКА SHAZAM] {e}")
        report_error("Shazam (распознавание)", e, user_ctx(message.from_user))
        safe_edit(tl(lang, 'sh_error'), chat_id, msg.message_id)
    finally:
        for path in {file_path, sample}:
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass


def shazam_worker(message):
    work_dir = None
    try:
        media = message.voice or message.video_note or message.audio
        file_info = bot.get_file(media.file_id)
        downloaded = bot.download_file(file_info.file_path)
        ext = os.path.splitext(file_info.file_path)[1] or '.mp3'
        work_dir = make_temp_dir()
        input_file = os.path.join(work_dir, f"input{ext}")
        with open(input_file, 'wb') as f:
            f.write(downloaded)
        process_shazam(input_file, message)
    except Exception as e:
        print(f"[ОШИБКА ФАЙЛА] {e}")
        report_error("Обработка аудио/голосового", e, user_ctx(message.from_user))
        bot.reply_to(message, tr(message.from_user.id, 'file_error'))
    finally:
        if work_dir:
            shutil.rmtree(work_dir, ignore_errors=True)


def edit_intake(message):
    """Принимает mp3/m4a в режиме редактора и возвращает его с кнопками правки."""
    chat_id = message.chat.id
    user = message.from_user
    try:
        if message.content_type == 'audio':
            media = message.audio
            title, performer = media.title, media.performer
        else:
            media = message.document
            title = performer = None
        file_name = media.file_name or ""
        if media.file_size and media.file_size > 20 * 1024 * 1024:
            bot.reply_to(message, tr(user.id, 'edit_big'))
            return
        if not (title and performer):
            parsed_title, parsed_performer = clean_metadata(title or os.path.splitext(file_name)[0] or "Без названия",
                                                            performer or "Unknown")
            title = title or parsed_title
            performer = performer or parsed_performer
        title, performer = title[:120], performer[:120]

        status = bot.reply_to(message, tr(user.id, 'edit_accepting'))
        if message.content_type == 'audio':
            sent = bot.send_audio(chat_id, media.file_id, caption=CAPTION, timeout=60)
        else:
            audio = BytesIO(bot.download_file(bot.get_file(media.file_id).file_path))
            audio.name = file_name or "track.mp3"
            sent = send_audio_safe(chat_id, audio, title, performer)
        register_track(chat_id, user.id, sent, title, performer)
        waiting.pop(user.id, None)
        safe_edit(tr(user.id, 'edit_got', performer=h(performer), title=h(title)), chat_id, status.message_id)
        write_log(user.username, user.id, "Редактор", f"{performer} - {title}", "Файл получен")
    except Exception as e:
        print(f"[ОШИБКА РЕДАКТОРА (ФАЙЛ)] {e}")
        report_error("Редактор: приём файла", e, user_ctx(user))
        bot.reply_to(message, tr(user.id, 'edit_intake_fail'))


@bot.message_handler(content_types=['document'])
def handle_document(message):
    state = get_waiting(message.from_user.id)
    if not state or state['action'] != 'edit_audio':
        return
    lang = get_lang(message.from_user.id)
    doc = message.document
    ext = os.path.splitext(doc.file_name or "")[1].lower()
    if ext not in ('.mp3', '.m4a') and (doc.mime_type or '') not in ('audio/mpeg', 'audio/mp4', 'audio/x-m4a'):
        bot.reply_to(message, tl(lang, 'doc_bad'))
        return
    threading.Thread(target=edit_intake, args=(message,), daemon=True).start()


@bot.message_handler(content_types=['voice', 'video_note', 'audio'])
def handle_voice(message):
    if message.chat.type != 'private':
        return   # в группах не распознаём каждое голосовое
    state = get_waiting(message.from_user.id)
    if state and state['action'] == 'edit_audio':
        if message.content_type == 'audio':
            threading.Thread(target=edit_intake, args=(message,), daemon=True).start()
        else:
            bot.reply_to(message, tr(message.from_user.id, 'ed_need_audio'))
        return
    media = message.voice or message.video_note or message.audio
    if media.file_size and media.file_size > 20 * 1024 * 1024:
        bot.reply_to(message, tr(message.from_user.id, 'file_big'))
        return
    add_user(message.from_user.id, message.from_user.username, message.from_user.language_code)
    if too_fast(message.from_user.id):
        bot.reply_to(message, tr(message.from_user.id, 'flood'))
        return
    threading.Thread(target=shazam_worker, args=(message,), daemon=True).start()


@bot.message_handler(content_types=['photo'])
def handle_photo(message):
    user_id = message.from_user.id
    state = get_waiting(user_id)
    if not state or state['action'] != 'cover':
        return
    waiting.pop(user_id, None)
    lang = get_lang(user_id)
    status = bot.reply_to(message, tl(lang, 'ed_cover_wait'))
    try:
        file_info = bot.get_file(message.photo[-1].file_id)
        cover = bot.download_file(file_info.file_path)
        apply_track_edit(message.chat.id, user_id, state['msg_id'], cover_bytes=cover)
        bot.edit_message_text(tl(lang, 'ed_cover_done'), message.chat.id, status.message_id)
        bump(user_id, 'edits', message.chat.id)
    except UserError as e:
        safe_edit(str(e), message.chat.id, status.message_id)
    except Exception as e:
        print(f"[ОШИБКА ОБЛОЖКИ] {e}")
        report_error("Редактор: обложка", e, user_ctx(message.from_user))
        safe_edit(tl(lang, 'ed_cover_fail'), message.chat.id, status.message_id)
