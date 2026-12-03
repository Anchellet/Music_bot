"""Отправка треков и их редактирование."""
import os
import shutil
from io import BytesIO

from config import CAPTION, MAX_TRACKS_IN_MEMORY, UserError, bot, user_tracks_data
from database import delete_user_track, load_user_track, save_inline_cache, save_user_track, tr
from helpers import make_temp_dir, make_thumb
from keyboards import get_track_edit_menu


def audio_thumb_id(audio):
    thumb = getattr(audio, 'thumbnail', None) or getattr(audio, 'thumb', None)
    return thumb.file_id if thumb else None


def send_audio_safe(chat_id, audio, title, performer, thumb_path=None, duration=None):
    """Работает и со старыми (thumb), и с новыми (thumbnail) версиями pyTelegramBotAPI."""
    kwargs = {'title': title, 'performer': performer, 'caption': CAPTION, 'timeout': 120}
    if duration:
        kwargs['duration'] = int(duration)
    thumb_file = open(thumb_path, 'rb') if thumb_path and os.path.exists(thumb_path) else None
    try:
        if thumb_file:
            try:
                return bot.send_audio(chat_id, audio, thumbnail=thumb_file, **kwargs)
            except TypeError:
                if hasattr(audio, 'seek'):
                    audio.seek(0)
                thumb_file.seek(0)
                return bot.send_audio(chat_id, audio, thumb=thumb_file, **kwargs)
        return bot.send_audio(chat_id, audio, **kwargs)
    finally:
        if thumb_file:
            thumb_file.close()


def remember_track(user_id, msg_id, data):
    user_tracks_data[(user_id, msg_id)] = data
    while len(user_tracks_data) > MAX_TRACKS_IN_MEMORY:
        user_tracks_data.popitem(last=False)
    save_user_track(user_id, msg_id, data)


def forget_track(user_id, msg_id):
    user_tracks_data.pop((user_id, msg_id), None)
    delete_user_track(user_id, msg_id)


def get_track(user_id, msg_id):
    data = user_tracks_data.get((user_id, msg_id))
    if data:
        return data
    data = load_user_track(user_id, msg_id)  # после перезапуска берём из базы
    if data:
        user_tracks_data[(user_id, msg_id)] = data
    return data


def register_track(chat_id, user_id, sent, title, performer):
    """Запоминает трек и вешает под него кнопки."""
    data = {'file_id': sent.audio.file_id, 'thumb_id': audio_thumb_id(sent.audio),
            'title': title, 'performer': performer, 'msg_id': sent.message_id}
    remember_track(user_id, sent.message_id, data)
    try:
        bot.edit_message_reply_markup(chat_id, sent.message_id,
                                      reply_markup=get_track_edit_menu(user_id, sent.message_id, group=chat_id < 0))
    except Exception as e:
        print(f"[КНОПКИ] {e}")
    return data


def apply_track_edit(chat_id, user_id, msg_id, title=None, performer=None, cover_bytes=None):
    """Telegram не меняет теги при отправке по file_id, поэтому файл загружается заново."""
    data = get_track(user_id, msg_id)
    if not data:
        raise UserError(tr(user_id, 'expired_track'))
    new_title = (title if title is not None else data['title'])[:120]
    new_performer = (performer if performer is not None else data['performer'])[:120]

    work_dir = make_temp_dir()
    try:
        audio_bytes = bot.download_file(bot.get_file(data['file_id']).file_path)
        thumb_path = os.path.join(work_dir, 'thumb.jpg')
        if cover_bytes:
            make_thumb(cover_bytes, thumb_path)
        elif data.get('thumb_id'):
            make_thumb(bot.download_file(bot.get_file(data['thumb_id']).file_path), thumb_path)
        audio = BytesIO(audio_bytes)
        audio.name = 'track.mp3'
        sent = send_audio_safe(chat_id, audio, new_title, new_performer, thumb_path)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

    forget_track(user_id, msg_id)
    try:
        bot.delete_message(chat_id, msg_id)
    except Exception:
        pass
    register_track(chat_id, user_id, sent, new_title, new_performer)
    save_inline_cache(f"{new_performer} {new_title}", sent.audio.file_id, new_title, new_performer)
