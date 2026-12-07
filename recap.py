"""Итоги недели и месяца: что человек слушал за период, автоматическая рассылка (по желанию) и очистка истории."""
import datetime
import time
from collections import Counter

from telebot import types

from artists import first_artist
from config import bot
from database import add_user, db, db_write, get_kv, get_lang, season_key, set_kv
from errors import report_error
from helpers import h, progress_bar, safe_edit, short
from texts import tl

FMT = "%Y-%m-%d %H:%M:%S"
PERIODS = {'w': 7, 'm': 30}       # неделя и месяц: последние 7 и 30 дней
SEND_AFTER_HOUR = 10               # рассылка уходит не раньше 10 утра по времени сервера


def collect(user_id, days):
    """Цифры человека за последние days дней и для сравнения за такой же период перед ними."""
    now = datetime.datetime.now()
    since = (now - datetime.timedelta(days=days)).strftime(FMT)
    before = (now - datetime.timedelta(days=2 * days)).strftime(FMT)
    rows = db("SELECT query, substr(ts, 1, 10) FROM history WHERE user_id = ? AND ts >= ?", (user_id, since), "all")
    previous = db("SELECT COUNT(*) FROM history WHERE user_id = ? AND ts >= ? AND ts < ?",
                  (user_id, before, since), "one")[0]
    searches = db("SELECT COUNT(*) FROM search_log WHERE user_id = ? AND ts >= ?", (user_id, since), "one")[0]
    artists, songs, names, active_days = Counter(), Counter(), {}, set()
    for query, day in rows:
        active_days.add(day)
        if not query:
            continue
        songs[query] += 1
        if " - " in query:
            artist = first_artist(query.split(" - ", 1)[0])
            if artist and artist.lower() != "unknown":
                artists[artist.lower()] += 1
                names.setdefault(artist.lower(), artist)
    quiz = db("SELECT COALESCE(SUM(points), 0) FROM quiz_season_scores WHERE season = ? AND user_id = ?",
              (season_key(), user_id), "one")[0]
    return {'tracks': len(rows), 'previous': previous, 'days': len(active_days), 'searches': searches,
            'artists': [(names[key], count) for key, count in artists.most_common(3)],
            'songs': songs.most_common(3), 'quiz': quiz}


def recap_text(user_id, key):
    lang = get_lang(user_id)
    days = PERIODS[key]
    data = collect(user_id, days)
    today = datetime.date.today()
    period = f"{today - datetime.timedelta(days=days - 1):%d.%m}–{today:%d.%m}"
    head = tl(lang, 'rc_title_week' if key == 'w' else 'rc_title_month', period=period)
    if not data['tracks'] and not data['searches']:
        return head + "\n\n" + tl(lang, 'rc_empty')
    diff = data['tracks'] - data['previous']
    delta = " " + tl(lang, 'rc_delta', sign="+" if diff > 0 else "−", n=abs(diff)) if diff else ""
    lines = [head, "", tl(lang, 'rc_tracks', n=data['tracks'], delta=delta),
             tl(lang, 'rc_days', n=data['days'], span=days), tl(lang, 'rc_searches', n=data['searches'])]
    if data['artists']:
        top = data['artists'][0][1]
        rows = "\n".join(f"{progress_bar(count * 100 / top, 5)} {h(short(name, 28))} · {count}"
                         for name, count in data['artists'])
        lines += ["", tl(lang, 'rc_artists'), rows]
    if data['songs']:
        rows = "\n".join(f"{i + 1}. {h(short(query, 45))}" for i, (query, _) in enumerate(data['songs']))
        lines += ["", tl(lang, 'rc_songs'), rows]
    if key == 'w' and data['quiz']:
        lines += ["", tl(lang, 'rc_quiz', n=data['quiz'])]
    return "\n".join(lines)


def auto_enabled(user_id):
    return get_kv(f"recap_auto_{user_id}", '0') == '1'


def recap_markup(user_id, key):
    lang = get_lang(user_id)
    markup = types.InlineKeyboardMarkup()
    markup.row(types.InlineKeyboardButton(("• " if key == 'w' else "") + tl(lang, 'rc_week'), callback_data="rc_show_w"),
               types.InlineKeyboardButton(("• " if key == 'm' else "") + tl(lang, 'rc_month'), callback_data="rc_show_m"))
    markup.add(types.InlineKeyboardButton(tl(lang, 'rc_auto_on' if auto_enabled(user_id) else 'rc_auto_off'),
                                          callback_data=f"rc_auto_{key}"))
    markup.row(types.InlineKeyboardButton(tl(lang, 'rc_clear_old'), callback_data=f"rc_old_{key}"),
               types.InlineKeyboardButton(tl(lang, 'rc_clear'), callback_data=f"rc_ask_{key}"))
    markup.add(types.InlineKeyboardButton(tl(lang, 'back'), callback_data="profile_back"))
    return markup


def clear_history(user_id, older_than_days=None):
    """Удаляет историю скачиваний и журнал поиска человека (всё или старше N дней). Возвращает число записей."""
    if older_than_days is None:
        return db_write("DELETE FROM history WHERE user_id = ?", (user_id,)) + \
            db_write("DELETE FROM search_log WHERE user_id = ?", (user_id,))
    cutoff = (datetime.datetime.now() - datetime.timedelta(days=older_than_days)).strftime(FMT)
    return db_write("DELETE FROM history WHERE user_id = ? AND ts < ?", (user_id, cutoff)) + \
        db_write("DELETE FROM search_log WHERE user_id = ? AND ts < ?", (user_id, cutoff))


def handle_recap_callback(call, data):
    """Кнопки итогов. True, если это наша кнопка."""
    if not data.startswith("rc_") or call.message is None:
        return False
    user_id = call.from_user.id
    chat_id, message_id = call.message.chat.id, call.message.message_id
    lang = get_lang(user_id)
    parts = data.split("_")
    action = parts[1] if len(parts) > 1 else "show"
    key = parts[2] if len(parts) > 2 and parts[2] in PERIODS else 'w'

    def render(prefix=""):
        safe_edit(prefix + recap_text(user_id, key), chat_id, message_id, recap_markup(user_id, key))

    if action == "auto":
        set_kv(f"recap_auto_{user_id}", '0' if auto_enabled(user_id) else '1')
        render()
    elif action == "ask":
        markup = types.InlineKeyboardMarkup()
        markup.row(types.InlineKeyboardButton(tl(lang, 'rc_yes'), callback_data=f"rc_yes_{key}"),
                   types.InlineKeyboardButton(tl(lang, 'pl_no'), callback_data=f"rc_show_{key}"))
        total = db("SELECT COUNT(*) FROM history WHERE user_id = ?", (user_id,), "one")[0]
        safe_edit(tl(lang, 'rc_clear_ask', n=total), chat_id, message_id, markup)
    elif action == "yes":
        removed = clear_history(user_id)
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton(tl(lang, 'back'), callback_data=f"rc_show_{key}"))
        safe_edit(tl(lang, 'rc_cleared', n=removed), chat_id, message_id, markup)
    elif action == "old":
        removed = clear_history(user_id, older_than_days=30)
        render(tl(lang, 'rc_old_done', n=removed) + "\n\n")
    else:
        render()
    return True


@bot.message_handler(commands=['recap'])
def recap_command(message):
    user = message.from_user
    if user is None or message.chat.type != 'private':
        return
    add_user(user.id, user.username, user.language_code)
    bot.send_message(message.chat.id, recap_text(user.id, 'w'), parse_mode='HTML', reply_markup=recap_markup(user.id, 'w'))


# =====================================================================
#  АВТОМАТИЧЕСКАЯ РАССЫЛКА (только тем, кто сам включил)
# =====================================================================
def send_digest(key):
    rows = db("SELECT substr(key, 12) FROM kv WHERE key LIKE 'recap_auto_%' AND value = '1'", fetch="all")
    for (raw,) in rows:
        try:
            user_id = int(raw)
        except ValueError:
            continue
        try:
            if not collect(user_id, PERIODS[key])['tracks']:
                continue                                    # за период ничего не слушал: не беспокоим
            bot.send_message(user_id, recap_text(user_id, key), parse_mode='HTML', reply_markup=recap_markup(user_id, key))
        except Exception as e:
            print(f"[ИТОГИ РАССЫЛКА {user_id}] {e}")
            if "blocked" in str(e) or "deactivated" in str(e):
                set_kv(f"recap_auto_{user_id}", '0')
        time.sleep(0.1)


def recap_tick():
    now = datetime.datetime.now()
    if now.hour < SEND_AFTER_HOUR:
        return
    week, month = season_key(), now.strftime("%Y-%m")
    if get_kv('recap_week_sent') != week:
        set_kv('recap_week_sent', week)                     # отмечаем заранее, чтобы при сбое не слать повторно
        send_digest('w')
    if get_kv('recap_month_sent') != month:
        set_kv('recap_month_sent', month)
        send_digest('m')


def recap_scheduler():
    time.sleep(120)
    while True:
        try:
            recap_tick()
        except Exception as e:
            print(f"[ИТОГИ] {e}")
            report_error("Рассылка итогов", e)
        time.sleep(1800)
