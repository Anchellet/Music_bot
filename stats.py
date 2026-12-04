"""Статистика для админа: сводка за период и график по дням."""
import collections
import datetime
import time
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont
from telebot import types

from artists import first_artist
from config import ADMIN_ID, bot
from database import db, ref_summary
from helpers import h, safe_edit


def _day_list(days):
    today = datetime.date.today()
    return [today - datetime.timedelta(days=days - 1 - i) for i in range(days)]


def daily_series(days):
    """Списки по дням: новые пользователи, активные, скачанные треки."""
    ds = _day_list(days)
    first = ds[0].isoformat()

    def per_day(sql):
        rows = dict(db(sql, (first,), "all"))
        return [rows.get(d.isoformat(), 0) for d in ds]

    new = per_day("SELECT join_date, COUNT(*) FROM users WHERE join_date >= ? GROUP BY join_date")
    active = per_day("SELECT day, COUNT(*) FROM daily_activity WHERE day >= ? GROUP BY day")
    downloads = per_day("SELECT substr(ts, 1, 10), COUNT(*) FROM history WHERE ts >= ? GROUP BY 1")
    return ds, new, active, downloads


def _font(size):
    for name in ("DejaVuSans.ttf", "arial.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def chart_png(days=14):
    """PNG с тремя столбчатыми графиками (подписи на латинице, чтобы шрифт точно подошёл)."""
    ds, new, active, downloads = daily_series(days)
    panels = [("New users", new, (88, 166, 255)), ("Active users", active, (126, 231, 135)),
              ("Downloads", downloads, (255, 166, 87))]
    width, panel_h = 900, 250
    img = Image.new("RGB", (width, panel_h * len(panels) + 10), (22, 27, 34))
    draw = ImageDraw.Draw(img)
    title_font, small_font = _font(18), _font(12)
    step = 1 if days <= 10 else (2 if days <= 16 else 3)
    for index, (title, values, color) in enumerate(panels):
        top = index * panel_h + 10
        left, right = 52, width - 18
        base = top + panel_h - 48
        chart_h = panel_h - 92
        draw.text((left, top + 2), f"{title}   total {sum(values)}, peak {max(values)}", fill=(230, 237, 243), font=title_font)
        peak = max(max(values), 1)
        for frac in (0, 0.5, 1):
            y = base - chart_h * frac
            draw.line((left, y, right, y), fill=(48, 54, 61))
            draw.text((6, y - 7), str(int(round(peak * frac))), fill=(139, 148, 158), font=small_font)
        slot = (right - left) / len(values)
        bar = max(slot * 0.62, 2)
        for i, value in enumerate(values):
            x0 = left + i * slot + (slot - bar) / 2
            y0 = base - chart_h * value / peak
            draw.rectangle((x0, y0, x0 + bar, base), fill=color)
            if value and len(values) <= 16:
                draw.text((x0, y0 - 14), str(value), fill=(230, 237, 243), font=small_font)
            if (len(values) - 1 - i) % step == 0:      # подписываем и самый правый день (сегодня)
                draw.text((x0 - 4, base + 6), ds[i].strftime("%d.%m"), fill=(139, 148, 158), font=small_font)
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    buf.name = "stats.png"
    return buf


def _count(sql, params=()):
    return db(sql, params, "one")[0] or 0


def stats_text(days=14):
    today = datetime.date.today()
    d = lambda n: (today - datetime.timedelta(days=n)).isoformat()
    since = d(days - 1)
    total_users = _count("SELECT COUNT(*) FROM users")
    lines = [f"📈 <b>Статистика</b> (график и топы за {days} дн.)\n"]
    lines.append(f"👥 <b>Пользователи:</b> {total_users}\n"
                 f"   новых: сегодня +{_count('SELECT COUNT(*) FROM users WHERE join_date >= ?', (d(0),))}, "
                 f"7 дн. +{_count('SELECT COUNT(*) FROM users WHERE join_date >= ?', (d(6),))}, "
                 f"30 дн. +{_count('SELECT COUNT(*) FROM users WHERE join_date >= ?', (d(29),))}")
    active = lambda n: _count("SELECT COUNT(DISTINCT user_id) FROM daily_activity WHERE day >= ?", (d(n),))
    lines.append(f"🔥 <b>Активные:</b> сегодня {active(0)}, 7 дн. {active(6)}, 30 дн. {active(29)}")
    dls = lambda n: _count("SELECT COUNT(*) FROM history WHERE ts >= ?", (d(n),))
    lines.append(f"🎵 <b>Скачано:</b> сегодня {dls(0)}, 7 дн. {dls(6)}, 30 дн. {dls(29)}, всего {_count('SELECT COUNT(*) FROM history')}")

    tops = db("SELECT query, COUNT(*) FROM history WHERE ts >= ? AND query IS NOT NULL GROUP BY query "
              "ORDER BY COUNT(*) DESC LIMIT 5", (since,), "all")
    if tops:
        lines.append("\n🏆 <b>Топ треков:</b>\n" + "\n".join(f"{i + 1}. {h(q[:50])} — {n}" for i, (q, n) in enumerate(tops)))
    artists = collections.Counter()
    for (query,) in db("SELECT query FROM history WHERE ts >= ? AND query LIKE '% - %' LIMIT 5000", (since,), "all"):
        name = first_artist(query.split(" - ", 1)[0]).strip()
        if name and name.lower() != "unknown":
            artists[name] += 1
    if artists:
        lines.append("\n🎤 <b>Топ исполнителей:</b>\n" + "\n".join(
            f"{i + 1}. {h(name[:40])} — {n}" for i, (name, n) in enumerate(artists.most_common(5))))

    langs = db("SELECT COALESCE(lang, '?'), COUNT(*) FROM users GROUP BY lang ORDER BY COUNT(*) DESC", fetch="all")
    if langs and total_users:
        lines.append("\n🌐 <b>Языки:</b> " + ", ".join(f"{code} {round(n * 100 / total_users)}%" for code, n in langs))
    groups = _count("SELECT COUNT(*) FROM chats")
    quiz_chats = _count("SELECT COUNT(*) FROM chat_settings WHERE quiz_enabled = 1")
    lines.append(f"\n💬 <b>Группы:</b> {groups} (за 30 дн. активны {_count('SELECT COUNT(*) FROM chats WHERE last_seen >= ?', (d(29),))}), "
                 f"автовикторины включены: {quiz_chats}")
    lines.append(f"🎼 Плейлистов: {_count('SELECT COUNT(*) FROM playlists')}, треков в них: {_count('SELECT COUNT(*) FROM playlist_tracks')}\n"
                 f"🔔 Подписок на новинки: {_count('SELECT COUNT(*) FROM subscriptions')}, "
                 f"🏅 достижений выдано: {_count('SELECT COUNT(*) FROM achievements')}")
    played = db("SELECT COUNT(DISTINCT user_id), COALESCE(SUM(wins), 0) FROM quiz_scores", fetch="one")
    lines.append(f"🎮 Викторина: игроков {played[0]}, верных ответов {played[1]}")

    refs = ref_summary()[:3]
    if refs:
        lines.append("\n🔗 <b>Реклама:</b> " + "; ".join(f"{h(code)}: {total} (польз. {active or 0})" for code, total, new, active in refs))
    since_ts = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 86400))
    errors = db("SELECT place, COUNT(*) FROM errors_log WHERE ts >= ? GROUP BY place ORDER BY COUNT(*) DESC LIMIT 3", (since_ts,), "all")
    total_err = sum(n for _, n in errors)
    lines.append("\n🚨 <b>Ошибки за 24 ч:</b> " + (f"{total_err} (" + ", ".join(f"{h(p)} ×{n}" for p, n in errors) + ")" if errors else "нет"))
    return "\n".join(lines)


def stats_markup(days):
    markup = types.InlineKeyboardMarkup()
    markup.row(*[types.InlineKeyboardButton(f"{'• ' if n == days else ''}{n} дн.", callback_data=f"st_{n}") for n in (7, 14, 30)])
    markup.add(types.InlineKeyboardButton("📈 График", callback_data=f"stchart_{days}"),
               types.InlineKeyboardButton("⬅️ В админку", callback_data="admin_stats"))
    return markup


def send_stats(chat_id, days=14, edit_id=None, with_chart=True):
    text = stats_text(days)
    if edit_id:
        safe_edit(text, chat_id, edit_id, stats_markup(days))
        return
    if with_chart:
        try:
            bot.send_photo(chat_id, chart_png(days), caption=f"📈 {days} дн.")
        except Exception as e:
            print(f"[СТАТИСТИКА ГРАФИК] {e}")
    bot.send_message(chat_id, text, parse_mode='HTML', reply_markup=stats_markup(days))


def handle_stats_callback(call, data):
    """Кнопки статистики (только админ). True, если кнопка из этого модуля."""
    if not (data.startswith("st_") or data.startswith("stchart_")):
        return False
    if call.from_user.id != ADMIN_ID:
        return True
    chat_id, message_id = call.message.chat.id, call.message.message_id
    days = max(1, min(int(data.split("_")[1]), 90))
    if data.startswith("stchart_"):
        bot.send_photo(chat_id, chart_png(days), caption=f"📈 {days} дн.")
    else:
        send_stats(chat_id, days, edit_id=message_id)
    return True
