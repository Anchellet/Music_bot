"""Админ-панель, рекламные ссылки, рассылка."""
import time
from io import BytesIO

import telebot
from telebot import types
import telebot

from config import ADMIN_ID, bot
from database import bot_link, get_all_users, get_total_stats, make_ref_code, ref_summary, ref_users
from errors import report_error
from helpers import h, now_str, safe_edit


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
