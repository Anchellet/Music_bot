"""Точка входа: запуск бота. Остальной код лежит в соседних модулях."""
import os
import shutil
import threading
import time

from telebot import types

from artists import release_watcher
from backup import auto_restore_if_empty, backup_scheduler
from config import ADMIN_ID, BOT_USERNAME, DOWNLOADS, SEARCH_TTL_SEC, SET_PROFILE_TEXTS, VERSION, WAIT_TTL_SEC, bot, last_action, search_ttl_cache, user_search_cache, waiting
from database import init_db
from errors import AdminExceptionHandler
from helpers import clear_old_files, trim_memory
from premium_emoji import install_premium_emoji
from duels import duel_scheduler
from quiz import quiz_scheduler
from recap import recap_scheduler
from sources import check_youtube

# Обработчики регистрируются при импорте модулей. Порядок важен:
# сначала команды, затем общий обработчик текста, затем остальное.
import commands  # noqa: F401
import admin  # noqa: F401
import quiz  # noqa: F401
import duels  # noqa: F401   (до messages: иначе общий обработчик текста перехватит /duel)
import recap  # noqa: F401   (до messages: иначе общий обработчик текста перехватит /recap)
import premium_emoji  # noqa: F401
import messages  # noqa: F401
import callbacks  # noqa: F401
import media  # noqa: F401
import inline  # noqa: F401


def janitor():
    """Раз в 10 минут чистит старые временные папки и устаревшие кэши."""
    while True:
        time.sleep(600)
        try:
            now = time.time()
            if os.path.isdir(DOWNLOADS):
                for name in os.listdir(DOWNLOADS):
                    path = os.path.join(DOWNLOADS, name)
                    if now - os.path.getmtime(path) > 1800:
                        shutil.rmtree(path, ignore_errors=True) if os.path.isdir(path) else os.remove(path)
            for uid in [u for u, s in user_search_cache.items() if now - s['ts'] > 1800]:
                user_search_cache.pop(uid, None)
            for key in [k for k, v in search_ttl_cache.items() if now - v[0] > SEARCH_TTL_SEC]:
                search_ttl_cache.pop(key, None)
            for uid in [u for u, s in waiting.items() if now - s['ts'] > WAIT_TTL_SEC]:
                waiting.pop(uid, None)
            for uid in [u for u, t in last_action.items() if now - t > 3600]:
                last_action.pop(uid, None)
        except Exception as e:
            print(f"[JANITOR] {e}")
        trim_memory(force=True)


def youtube_startup_check():
    """При каждом запуске проверяет, работает ли YouTube, и пишет итог в журнал и админу."""
    try:
        r = check_youtube()
        mark = lambda ok: "✅" if ok else "❌"
        if r['search'] and r['extract'] and not r['degraded']:
            verdict = "✅ YouTube работает"
        elif r['search'] or r['extract']:
            verdict = "⚠️ YouTube работает частично"
        else:
            verdict = "❌ YouTube не работает: 10 минут ищу через SoundCloud и Deezer"
        text = (f"{verdict}\n"
                f"{mark(r['search'])} Поиск: {r['search_note']}\n"
                f"{mark(r['extract'])} Получение видео: {r['extract_note']}\n"
                f"yt-dlp {r['version']}, проверка заняла {r['seconds']} с")
        print(f"[YOUTUBE] {text}", flush=True)
        bot.send_message(ADMIN_ID, text)
    except Exception as e:
        print(f"[ПРОВЕРКА YOUTUBE] {e}")


def setup_bot_profile():
    try:
        bot.set_my_commands([
            types.BotCommand("start", "Запустить бота"),
            types.BotCommand("help", "Как пользоваться"),
            types.BotCommand("cancel", "Отменить действие"),
        ])
        bot.set_my_short_description("🎵 Скачать музыку в mp3 по названию. Shazam по аудио, тексты песен, инлайн-режим. Бесплатно")
        bot.set_my_description(
            "🎵 Бот для поиска и скачивания музыки в mp3.\n\n"
            "🔎 Напиши название песни или пришли ссылку на YouTube/SoundCloud\n"
            "🎤 Shazam: отправь голосовое или аудио, и я найду, что играет\n"
            "📜 Тексты песен, редактор названия, автора и обложки\n"
            f"⚡ Инлайн-режим: набери {BOT_USERNAME} в любом чате\n\n"
            "Скачать песню, mp3, music downloader, song finder. Быстро и бесплатно.")
    except Exception as e:
        print(f"[ПРОФИЛЬ БОТА] {e}")


if __name__ == '__main__':
    clear_old_files()
    auto_restore_if_empty()          # если база пустая (например, после деплоя без диска), берём закреплённую копию
    init_db()
    install_premium_emoji()          # замена эмодзи на премиум во всех исходящих сообщениях (если добавлены наборы)
    threading.Thread(target=janitor, daemon=True).start()
    threading.Thread(target=release_watcher, daemon=True).start()
    threading.Thread(target=backup_scheduler, daemon=True).start()
    threading.Thread(target=quiz_scheduler, daemon=True).start()
    threading.Thread(target=duel_scheduler, daemon=True).start()
    threading.Thread(target=recap_scheduler, daemon=True).start()
    bot.exception_handler = AdminExceptionHandler()
    if SET_PROFILE_TEXTS:
        setup_bot_profile()
    print(f"✅ Бот версии {VERSION} успешно запущен! Админ-панель: /admin", flush=True)
    try:
        bot.send_message(ADMIN_ID, f"✅ Бот v{VERSION} запущен.\nЕсли появится ошибка, я пришлю её сюда. Проверка: /errtest")
    except Exception as e:
        print(f"[СТАРТ] не удалось написать админу: {e}")
    threading.Thread(target=youtube_startup_check, daemon=True).start()     # в фоне, чтобы не задерживать запуск
    bot.infinity_polling(skip_pending=True, timeout=20, long_polling_timeout=20)
