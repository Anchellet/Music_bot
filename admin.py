"""Админ-панель, рекламные ссылки, рассылка."""
import time
from io import BytesIO

import telebot
from telebot import types

from config import ADMIN_ID, DATA_DIR, DB_FILE, MAX_PARALLEL_DOWNLOADS, busy, busy_lock, bot
from database import bot_link, db, get_all_users, get_recent_errors, get_total_stats, make_ref_code, ref_summary, ref_users
from backup import pending_restore, send_backup
import os
import shutil
from errors import report_error
from helpers import h, now_str, safe_edit
from stats import send_stats
from sources import save_cookies


@bot.message_handler(content_types=['document'],
                     func=lambda m: m.from_user.id == ADMIN_ID and (m.caption or '').strip().startswith('/cookies'))
def admin_cookies_upload(message):
    """Админ присылает файл cookies.txt с подписью /cookies."""
    try:
        if message.document.file_size > 1024 * 1024:
            bot.reply_to(message, "❌ Файл слишком большой для cookies.txt")
            return
        data = bot.download_file(bot.get_file(message.document.file_id).file_path)
        if b'youtube.com' not in data or b'\t' not in data:
            bot.reply_to(message, "❌ Это не похоже на cookies.txt от YouTube (нужен формат Netscape)")
            return
        save_cookies(data)
        bot.send_message(message.chat.id, "✅ Куки обновлены. Попробуй скачать трек.")
        bot.delete_message(message.chat.id, message.message_id)   # чтобы куки не лежали в переписке
    except Exception as e:
        report_error("Загрузка куки", e)
        bot.send_message(message.chat.id, "❌ Не получилось обновить куки, подробности в журнале")


def admin_text():
    users, tracks, new_today, tracks_today = get_total_stats()
    return ("👑 <b>Админ-панель</b>\n\n"
            f"👥 Пользователей: <b>{users}</b> (сегодня +{new_today})\n"
            f"🎵 Скачано треков: <b>{tracks}</b> (сегодня {tracks_today})")


def admin_markup():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("📢 Рассылка", callback_data="admin_broadcast"),
        types.InlineKeyboardButton("📊 Обновить", callback_data="admin_stats"),
        types.InlineKeyboardButton("📋 Последние действия", callback_data="admin_logs"),
        types.InlineKeyboardButton("💾 База данных", callback_data="admin_backup"),
        types.InlineKeyboardButton("📄 Файл логов", callback_data="admin_logfile"),
        types.InlineKeyboardButton("🔗 Рекламные ссылки", callback_data="admin_links"),
        types.InlineKeyboardButton("📈 Статистика", callback_data="admin_fullstats"),
        types.InlineKeyboardButton("💾 Копия в чат + закреп", callback_data="admin_backupnow"),
    )
    return markup


@bot.message_handler(commands=['admin'])
def admin_panel(message):
    if message.from_user.id != ADMIN_ID:
        return
    bot.send_message(message.chat.id, admin_text(), parse_mode='HTML', reply_markup=admin_markup())


def refs_text():
    rows = ref_summary()
    if not rows:
        return ("🔗 <b>Рекламные ссылки</b>\n\nПока по ссылкам никто не заходил.\n\n"
                "Создать ссылку: <code>/link название</code>, например <code>/link tiktok</code>")
    lines = ["🔗 <b>Рекламные ссылки</b>\n"]
    for code, total, new, active in rows[:30]:
        lines.append(f"• <code>{h(code)}</code>: зашло <b>{total}</b> (новых {new or 0}, пользовались {active or 0})")
    lines.append("\nСписок людей: <code>/linkstats название</code>\nНовая ссылка: <code>/link название</code>")
    return "\n".join(lines)


@bot.message_handler(commands=['stats'])
def admin_stats_command(message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = (message.text or "").split()
    days = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 14
    send_stats(message.chat.id, max(1, min(days, 90)))


def _proc_status():
    values = {}
    try:
        with open('/proc/self/status', encoding='utf-8') as f:
            for line in f:
                key, _, value = line.partition(':')
                if key in ('VmRSS', 'VmHWM', 'Threads'):
                    values[key] = value.strip()
    except OSError:
        pass
    return values


@bot.message_handler(commands=['mem'])
def admin_mem_command(message):
    """Сколько памяти занимает бот и что лежит в кэшах: для настройки под твой хостинг."""
    if message.from_user.id != ADMIN_ID:
        return
    import quiz
    from artists import api_cache, pick_cache
    from bulk import playlist_cache
    from config import (DB_FILE, DOWNLOADS, MAX_PARALLEL_DOWNLOADS, busy, inline_entries, last_action, quiz_rounds,
                        search_ttl_cache, user_search_cache, user_tracks_data, waiting)
    from database import user_langs
    state = _proc_status()
    size = lambda p: os.path.getsize(p) / 1024 / 1024 if os.path.exists(p) else 0
    folder = 0
    if os.path.isdir(DOWNLOADS):
        for root, _, files in os.walk(DOWNLOADS):
            folder += sum(os.path.getsize(os.path.join(root, f)) for f in files if os.path.exists(os.path.join(root, f)))
    caches = {"треки пользователей": len(user_tracks_data), "результаты поиска": len(user_search_cache) + len(search_ttl_cache),
              "кэш Deezer": len(api_cache), "списки выбора": len(pick_cache), "плейлисты по ссылке": len(playlist_cache),
              "инлайн": len(inline_entries), "языки": len(user_langs), "ожидание ввода": len(waiting),
              "антифлуд": len(last_action), "раунды викторины": len(quiz_rounds), "пул викторины": len(quiz._pool['tracks'])}
    lines = ["🧠 <b>Память и нагрузка</b>",
             f"Сейчас: <b>{h(state.get('VmRSS', '?'))}</b>, пик: {h(state.get('VmHWM', '?'))}, потоков: {h(state.get('Threads', '?'))}",
             f"Загрузок идёт: {len(busy)} (максимум одновременно: {MAX_PARALLEL_DOWNLOADS})",
             f"База: {size(DB_FILE):.1f} МБ (+ журнал {size(DB_FILE + '-wal'):.1f} МБ), временные файлы: {folder / 1024 / 1024:.1f} МБ", "",
             "Кэши в памяти:"] + [f"• {name}: {count}" for name, count in caches.items()]
    bot.send_message(message.chat.id, "\n".join(lines), parse_mode='HTML')




@bot.message_handler(commands=['health', 'diag'])
def admin_health_command(message):
    """Show safe runtime diagnostics for the bot administrator."""
    if message.from_user is None or message.from_user.id != ADMIN_ID:
        return
    from config import VERSION
    try:
        db_state = db("PRAGMA quick_check", fetch="one")[0]
    except Exception as exc:
        db_state = f"check failed: {type(exc).__name__}"
    try:
        db_size = os.path.getsize(DB_FILE) / (1024 * 1024) if os.path.exists(DB_FILE) else 0
        free_gb = shutil.disk_usage(DATA_DIR).free / (1024 ** 3)
    except OSError:
        db_size, free_gb = 0, 0
    with busy_lock:
        active = len(busy)
    lines = [
        "<b>Bot health</b>",
        f"Version: <code>{h(VERSION)}</code>",
        f"SQLite: <b>{h(db_state)}</b> | database {db_size:.1f} MB",
        f"Free disk: {free_gb:.1f} GB",
        f"Active downloads: {active}/{MAX_PARALLEL_DOWNLOADS}",
        "", "Recent errors:",
    ]
    try:
        errors = get_recent_errors(5)
        lines.extend(f"- {h(ts)} | {h(place)}: <code>{h((text or '')[:180])}</code>" for ts, place, text in errors)
        if not errors:
            lines.append("- No recent errors")
    except Exception:
        lines.append("- Error log unavailable")
    bot.send_message(message.chat.id, "\n".join(lines)[:4000], parse_mode='HTML')


@bot.message_handler(commands=['backup'])
def admin_backup_command(message):
    if message.from_user.id != ADMIN_ID:
        return
    send_backup("вручную")


@bot.message_handler(commands=['restore'])
def admin_restore_command(message):
    """Ответь командой /restore на файл копии базы (musicbot_backup_….db.gz или .db)."""
    if message.from_user.id != ADMIN_ID:
        return
    doc = message.reply_to_message.document if message.reply_to_message else None
    if not doc:
        bot.reply_to(message, "↩️ Ответь командой /restore на сообщение с файлом копии базы.")
        return
    pending_restore[ADMIN_ID] = (doc.file_id, doc.file_name or "файл")
    markup = types.InlineKeyboardMarkup()
    markup.row(types.InlineKeyboardButton("✅ Да, заменить", callback_data="rst_yes"),
               types.InlineKeyboardButton("↩️ Отмена", callback_data="rst_no"))
    bot.reply_to(message, f"♻️ Заменить текущую базу данными из «{h(doc.file_name or 'файла')}»?\n"
                          "Текущая база перед этим сохранится отдельной копией.", reply_markup=markup)


@bot.message_handler(commands=['link'])
def admin_make_link(message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = (message.text or "").split(maxsplit=1)
    code = make_ref_code(parts[1]) if len(parts) > 1 else ""
    if not code:
        bot.reply_to(message, "Напиши название кампании: <code>/link tiktok</code>\n"
                              "Допустимы латиница, цифры, _ и -.", parse_mode='HTML')
        return
    bot.reply_to(message, f"🔗 Ссылка для <b>{h(code)}</b>:\n\n<code>{h(bot_link(code))}</code>\n\n"
                          f"Статистика: <code>/linkstats {h(code)}</code>",
                 parse_mode='HTML', disable_web_page_preview=True)


@bot.message_handler(commands=['links'])
def admin_links(message):
    if message.from_user.id != ADMIN_ID:
        return
    bot.send_message(message.chat.id, refs_text(), parse_mode='HTML')


@bot.message_handler(commands=['linkstats'])
def admin_link_stats(message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = (message.text or "").split(maxsplit=1)
    code = make_ref_code(parts[1]) if len(parts) > 1 else ""
    if not code:
        bot.send_message(message.chat.id, refs_text(), parse_mode='HTML')
        return
    rows = ref_users(code)
    if not rows:
        bot.reply_to(message, f"По ссылке «{code}» пока никто не заходил.\n{bot_link(code)}")
        return
    new = sum(1 for r in rows if r[3])
    active = sum(1 for r in rows if r[4])
    head = (f"🔗 <b>{h(code)}</b>\n"
            f"👥 Зашло: <b>{len(rows)}</b> (новых {new}, уже были {len(rows) - new})\n"
            f"🎵 Пользовались ботом: <b>{active}</b>\n\n")
    lines = []
    for uid, username, ts, is_new, queries in rows:
        who = f"@{h(username)}" if username else f"id {uid}"
        lines.append(f"{h(ts[5:16])} {who} {'🆕' if is_new else '↩️'} запросов: {queries}")
    body = "\n".join(lines[:40])
    if len(lines) > 40:
        body += f"\n… и ещё {len(lines) - 40} (полный список в файле)"
    bot.send_message(message.chat.id, head + body, parse_mode='HTML')
    if len(lines) > 40:
        plain = [f"{ts}\t{('@' + username) if username else 'id ' + str(uid)}\t{uid}\t"
                 f"{'новый' if is_new else 'уже был'}\tзапросов: {queries}"
                 for uid, username, ts, is_new, queries in rows]
        buf = BytesIO(("\n".join(plain)).encode('utf-8'))
        buf.name = f"link_{code}.txt"
        bot.send_document(message.chat.id, buf, caption=f"📄 Полный список: {code}")


def do_broadcast(chat_id, status_id, text):
    users = get_all_users()
    sent = failed = 0
    for index, uid in enumerate(users, 1):
        try:
            try:
                bot.send_message(uid, f"📢 <b>Сообщение от админа</b>\n\n{text}", parse_mode='HTML')
            except telebot.apihelper.ApiTelegramException as e:
                if "parse entities" not in str(e):
                    raise
                bot.send_message(uid, f"📢 Сообщение от админа\n\n{text}")
            sent += 1
        except Exception as e:
            failed += 1
            print(f"[РАССЫЛКА] {uid}: {e}")
        if index % 25 == 0:
            safe_edit(f"📤 Рассылка: {index}/{len(users)}…", chat_id, status_id)
        time.sleep(0.05)
    safe_edit(f"✅ <b>Рассылка завершена</b>\n\n📬 Доставлено: <b>{sent}</b>\n🚫 Не доставлено: <b>{failed}</b>",
              chat_id, status_id)


@bot.message_handler(commands=['errtest'])
def error_test_command(message):
    if message.from_user is None or message.from_user.id != ADMIN_ID:
        return
    report_error("Проверка уведомлений", RuntimeError(f"Тест: админ получает сообщения об ошибках ({now_str()})"))
