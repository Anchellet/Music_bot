"""Скачивание треков, прогресс, инлайн-загрузка, ссылки."""
import datetime
import os
import shutil
import time
import threading

from telebot import types

from achievements import bump, check_achievements
from config import ADMIN_ID, BOT_USERNAME, CAPTION, INLINE_CAPTION, MAX_DURATION_SEC, MAX_FILE_SIZE_MB, MAX_PARALLEL_DOWNLOADS, STORAGE_CHAT_ID, DownloadCancelled, UserError, bot, busy, busy_lock, download_slots, inline_entries, pool
from database import get_cached_track, get_lang, save_cached_track, save_inline_cache, save_to_history
from errors import report_error, user_ctx
from helpers import clean_metadata, fetch_bytes, h, make_temp_dir, make_thumb, progress_bar, safe_edit, trim_memory, write_log
from sources import SourceUnavailableError, download_audio, entry_from_link
from texts import DEFAULT_LANG, tl
from tracks import register_track, send_audio_safe

_cancel_lock = threading.Lock()
_cancel_events = {}

def cancel_download(user_id):
    with _cancel_lock:
        event = _cancel_events.get(user_id)
        if event is None:
            return False
        event.set()
        return True

def _cancel_markup(lang=DEFAULT_LANG):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(tl(lang, 'btn_cancel_dl'), callback_data="dl_cancel"))
    return markup


def make_progress_hook(chat_id, message_id, header, inline_id=None, lang=DEFAULT_LANG, cancel_event=None):
    state = {'last': 0.0, 'stage': 'download'}
    interval = 3.5 if inline_id else 2.5

    def push(text):
        if inline_id:
            safe_edit_inline(text, inline_id, inline_loading_markup(lang))
        else:
            safe_edit(text, chat_id, message_id, _cancel_markup(lang))

    def hook(d):
        if cancel_event is not None and cancel_event.is_set():
            raise DownloadCancelled()
        try:
            if d.get('status') == 'downloading':
                now = time.time()
                if now - state['last'] < interval:
                    return
                total = d.get('total_bytes') or d.get('total_bytes_estimate')
                if not total:
                    return
                state['last'] = now
                percent = int(d.get('downloaded_bytes', 0) * 100 / total)
                push(tl(lang, 'downloading', header=header, bar=progress_bar(percent), pct=percent))
            elif d.get('status') == 'finished' and state['stage'] == 'download':
                state['stage'] = 'convert'
                push(tl(lang, 'processing', header=header, bar=progress_bar(100)))
        except Exception:
            pass

    return hook


def run_download(chat_id, user, status_id, entry):
    user_id = user.id
    lang = get_lang(user_id)
    with busy_lock:
        if user_id in busy:
            bot.send_message(chat_id, tl(lang, 'busy'))
            return
        busy.add(user_id)
    cancel_event = threading.Event()
    with _cancel_lock:
        _cancel_events[user_id] = cancel_event

    work_dir = None
    got_slot = False
    try:
        with busy_lock:
            queued_ahead = max(0, len(busy) - MAX_PARALLEL_DOWNLOADS)
        duration = entry.get('duration') or 180
        eta_seconds = max(8, int(duration * 0.12 + 8 + queued_ahead * 25))
        safe_edit(tl(lang, 'queued', header=h(entry.get('title', ''))) +
                  "\n" + tl(lang, 'dl_eta', sec=eta_seconds), chat_id, status_id, _cancel_markup(lang))
        if entry.get('duration') and entry['duration'] > MAX_DURATION_SEC:
            safe_edit(tl(lang, 'too_long', mins=MAX_DURATION_SEC // 60), chat_id, status_id)
            return

        title, performer = clean_metadata(entry['title'], entry['uploader'])
        header = f"🎵 <b>{h(performer)} — {h(title)}</b>"

        # 1) Уже скачивали этот трек: отправляем по file_id мгновенно
        cached = get_cached_track(entry['key'])
        if cached:
            safe_edit(tl(lang, 'in_cache', header=header), chat_id, status_id)
            try:
                sent = bot.send_audio(chat_id, cached[0], caption=CAPTION, timeout=60)
                finish_download(chat_id, user, status_id, sent, title, performer, entry, cached_hit=True)
                return
            except Exception as e:
                print(f"[КЭШ] не вышло, качаю заново: {e}")

        # 2) Ограничиваем число одновременных загрузок
        if not download_slots.acquire(blocking=False):
            safe_edit(tl(lang, 'queued', header=header), chat_id, status_id)
            while not download_slots.acquire(timeout=0.5):
                if cancel_event.is_set():
                    raise DownloadCancelled()
        got_slot = True

        safe_edit(tl(lang, 'downloading', header=header, bar=progress_bar(0), pct=0), chat_id, status_id)
        bot.send_chat_action(chat_id, 'upload_voice')
        work_dir = make_temp_dir()
        thumb_future = pool.submit(fetch_bytes, entry.get('thumb'))  # обложка грузится параллельно

        hook = make_progress_hook(chat_id, status_id, header, lang=lang, cancel_event=cancel_event)
        info, mp3_file = download_audio(entry, work_dir, performer, title, hook, cancel_event=cancel_event)

        size_mb = os.path.getsize(mp3_file) / (1024 * 1024)
        if size_mb > MAX_FILE_SIZE_MB:
            safe_edit(tl(lang, 'too_big', mb=f"{size_mb:.0f}"), chat_id, status_id)
            return

        safe_edit(tl(lang, 'sending', header=header), chat_id, status_id)
        thumb_path = None
        try:
            thumb_bytes = thumb_future.result(timeout=8) or fetch_bytes(info.get('thumbnail'))
            if thumb_bytes:
                thumb_path = os.path.join(work_dir, 'thumb.jpg')
                make_thumb(thumb_bytes, thumb_path)
        except Exception as e:
            print(f"[ОБЛОЖКА] {e}")
            thumb_path = None

        duration = info.get('duration') or entry.get('duration')
        with open(mp3_file, 'rb') as audio:
            sent = send_audio_safe(chat_id, audio, title, performer, thumb_path, duration)
        finish_download(chat_id, user, status_id, sent, title, performer, entry, cached_hit=False)

    except DownloadCancelled:
        safe_edit(tl(lang, 'dl_cancelled'), chat_id, status_id)
    except UserError as e:
        safe_edit(str(e), chat_id, status_id)
    except SourceUnavailableError as e:
        print(f"[SOURCE UNAVAILABLE] {e}")
        safe_edit(tl(lang, 'dl_failed'), chat_id, status_id)
    except Exception as e:
        print(f"[ОШИБКА СКАЧИВАНИЯ] {e}")
        report_error("Скачивание трека", e, user_ctx(user, f"🎵 {entry.get('title', '')}\n🔗 {entry.get('url', '')}"))
        safe_edit(tl(lang, 'dl_failed'), chat_id, status_id)
    finally:
        if got_slot:
            download_slots.release()
        with busy_lock:
            busy.discard(user_id)
        with _cancel_lock:
            _cancel_events.pop(user_id, None)
        if work_dir:
            shutil.rmtree(work_dir, ignore_errors=True)
        trim_memory()


def finish_download(chat_id, user, status_id, sent, title, performer, entry, cached_hit):
    register_track(chat_id, user.id, sent, title, performer)
    save_to_history(user.id, f"{performer} - {title}")
    if not cached_hit:
        save_cached_track(entry['key'], sent.audio.file_id, title, performer)
    save_inline_cache(f"{performer} {title}", sent.audio.file_id, title, performer)
    write_log(user.username, user.id, "Выбор трека", f"{performer} - {title}",
              "из кэша" if cached_hit else "Успешно скачан")
    try:
        bot.delete_message(chat_id, status_id)
    except Exception:
        pass
    try:
        if datetime.datetime.now().hour < 5:
            bump(user.id, 'night')
        check_achievements(user.id, chat_id)
    except Exception as e:
        print(f"[ДОСТИЖЕНИЯ] {e}")


def remember_inline_entry(entry):
    inline_entries[entry['key']] = entry
    inline_entries.move_to_end(entry['key'])
    while len(inline_entries) > 500:
        inline_entries.popitem(last=False)


def inline_loading_markup(lang=DEFAULT_LANG):
    # Кнопка нужна, чтобы Telegram прислал боту inline_message_id и бот смог заменить сообщение треком
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(tl(lang, 'inline_loading_btn'), callback_data="inline_wait"))
    return markup


def safe_edit_inline(text, inline_id, markup=None):
    try:
        return bot.edit_message_text(text, inline_message_id=inline_id, parse_mode='HTML', reply_markup=markup)
    except Exception as e:
        if "not modified" not in str(e):
            print(f"[EDIT INLINE] {e}")
        return None


def inline_send_audio(inline_id, file_id, title, performer):
    """Заменяет сообщение «Загрузка…» самим треком. reply_markup не передаём, поэтому кнопка исчезает."""
    media = types.InputMediaAudio(file_id, caption=INLINE_CAPTION, title=title, performer=performer)
    bot.edit_message_media(media, inline_message_id=inline_id)


def inline_finish(user, entry, file_id, title, performer, cached_hit):
    save_to_history(user.id, f"{performer} - {title}")
    if not cached_hit:
        save_cached_track(entry['key'], file_id, title, performer)
    save_inline_cache(f"{performer} {title}", file_id, title, performer)
    write_log(user.username, user.id, "Инлайн", f"{performer} - {title}",
              "из кэша" if cached_hit else "Успешно скачан")
    check_achievements(user.id, user.id)


def run_inline_download(user, inline_id, entry):
    got_slot = False
    work_dir = None
    storage_msg = None
    title, performer = clean_metadata(entry['title'], entry['uploader'])
    header = f"🎵 <b>{h(performer)} — {h(title)}</b>"
    lang = get_lang(user.id)
    markup = inline_loading_markup(lang)
    try:
        if entry.get('duration') and entry['duration'] > MAX_DURATION_SEC:
            safe_edit_inline(tl(lang, 'too_long', mins=MAX_DURATION_SEC // 60), inline_id)
            return

        # 1) Уже скачивали: отправляем сразу
        cached = get_cached_track(entry['key'])
        if cached:
            try:
                inline_send_audio(inline_id, cached[0], title, performer)
                inline_finish(user, entry, cached[0], title, performer, cached_hit=True)
                return
            except Exception as e:
                print(f"[ИНЛАЙН КЭШ] не вышло, качаю заново: {e}")

        # 2) Очередь загрузок
        if not download_slots.acquire(blocking=False):
            safe_edit_inline(tl(lang, 'queued', header=header), inline_id, markup)
            download_slots.acquire()
        got_slot = True

        safe_edit_inline(tl(lang, 'downloading', header=header, bar=progress_bar(0), pct=0), inline_id, markup)
        work_dir = make_temp_dir()
        thumb_future = pool.submit(fetch_bytes, entry.get('thumb'))

        hook = make_progress_hook(None, None, header, inline_id=inline_id, lang=lang)
        info, mp3_file = download_audio(entry, work_dir, performer, title, hook)

        size_mb = os.path.getsize(mp3_file) / (1024 * 1024)
        if size_mb > MAX_FILE_SIZE_MB:
            safe_edit_inline(tl(lang, 'too_big', mb=f"{size_mb:.0f}"), inline_id)
            return

        safe_edit_inline(tl(lang, 'sending', header=header), inline_id, markup)
        thumb_path = None
        try:
            thumb_bytes = thumb_future.result(timeout=8) or fetch_bytes(info.get('thumbnail'))
            if thumb_bytes:
                thumb_path = os.path.join(work_dir, 'thumb.jpg')
                make_thumb(thumb_bytes, thumb_path)
        except Exception as e:
            print(f"[ОБЛОЖКА] {e}")
            thumb_path = None

        # Инлайн-сообщение нельзя заменить загруженным файлом, только file_id.
        # Поэтому сначала загружаем трек в служебный чат и берём оттуда file_id.
        duration = info.get('duration') or entry.get('duration')
        with open(mp3_file, 'rb') as audio:
            storage_msg = send_audio_safe(STORAGE_CHAT_ID, audio, title, performer, thumb_path, duration)
        file_id = storage_msg.audio.file_id
        inline_send_audio(inline_id, file_id, title, performer)
        inline_finish(user, entry, file_id, title, performer, cached_hit=False)

    except SourceUnavailableError as e:
        print(f"[INLINE SOURCE UNAVAILABLE] {e}")
        safe_edit_inline(tl(lang, 'dl_failed') + f"\n\n👉 {BOT_USERNAME}", inline_id)
    except Exception as e:
        print(f"[ОШИБКА ИНЛАЙН-ЗАГРУЗКИ] {e}")
        report_error("Инлайн-загрузка трека", e, user_ctx(user, f"🎵 {entry.get('title', '')}"))
        safe_edit_inline(tl(lang, 'dl_failed') + f"\n\n👉 {BOT_USERNAME}", inline_id)
    finally:
        if got_slot:
            download_slots.release()
        if work_dir:
            shutil.rmtree(work_dir, ignore_errors=True)
        trim_memory()
        if storage_msg is not None and STORAGE_CHAT_ID == ADMIN_ID:
            try:
                bot.delete_message(STORAGE_CHAT_ID, storage_msg.message_id)  # не засоряем личку админа
            except Exception:
                pass


def handle_link(message, url):
    user = message.from_user
    lang = get_lang(user.id)
    status = bot.reply_to(message, tl(lang, 'reading_link'), parse_mode='HTML')
    write_log(user.username, user.id, "Ссылка", url)
    try:
        entry = entry_from_link(url, lang)
    except UserError as e:
        safe_edit(str(e), message.chat.id, status.message_id)
        return
    run_download(message.chat.id, user, status.message_id, entry)
