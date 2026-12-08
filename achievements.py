"""Достижения, счётчики и серии дней."""
import datetime

from telebot import types

from artists import first_artist
from config import bot
from database import db, get_lang, get_stats, user_playlists
from helpers import now_str
from texts import tl


ACHIEVEMENTS = [
    ('first', '🎧', 'tracks', 1), ('t10', '🎶', 'tracks', 10), ('t50', '💿', 'tracks', 50),
    ('t100', '💯', 'tracks', 100), ('t500', '👑', 'tracks', 500),
    ('streak3', '🔥', 'streak', 3), ('streak7', '📅', 'streak', 7), ('streak30', '🏅', 'streak', 30),
    ('artists10', '🧭', 'artists', 10), ('artists30', '🌍', 'artists', 30),
    ('pl1', '🎼', 'playlists', 1), ('pltracks20', '📚', 'pltracks', 20),
    ('shazam5', '🎤', 'shazam', 5), ('lyrics10', '📜', 'lyrics', 10), ('edits3', '✏️', 'edits', 3),
    ('night', '🦉', 'night', 1),
    ('quiz5', '🧠', 'quiz_correct', 5), ('quiz25', '🎓', 'quiz_correct', 25),
    ('duel1', '⚔️', 'duel_wins', 1), ('duel10', '🤺', 'duel_wins', 10), ('champ', '🥇', 'quiz_champ', 1),
]


METRIC_TEXT = {'tracks': 'd_tracks', 'streak': 'd_streak', 'artists': 'd_artists', 'playlists': 'd_playlists',
               'pltracks': 'd_pltracks', 'shazam': 'd_shazam', 'lyrics': 'd_lyrics', 'edits': 'd_edits', 'night': 'd_night', 'quiz_correct': 'd_quiz',
               'duel_wins': 'd_duel', 'quiz_champ': 'd_champ'}


def bump(user_id, key, chat_id=None):
    """Увеличивает счётчик действия и проверяет достижения."""
    db("INSERT INTO counters (user_id, key, value) VALUES (?, ?, 1) "
       "ON CONFLICT(user_id, key) DO UPDATE SET value = value + 1", (user_id, key))
    if chat_id:
        check_achievements(user_id, chat_id)


def streaks(user_id):
    """(текущая серия дней, лучшая серия): дни, когда человек скачивал хотя бы один трек."""
    rows = db("SELECT DISTINCT substr(ts, 1, 10) FROM history WHERE user_id = ? AND ts IS NOT NULL", (user_id,), "all")
    days = set()
    for (value,) in rows:
        try:
            days.add(datetime.date.fromisoformat(value))
        except Exception:
            pass
    if not days:
        return 0, 0
    best = run = 0
    previous = None
    for day in sorted(days):
        run = run + 1 if previous and (day - previous).days == 1 else 1
        best = max(best, run)
        previous = day
    today = datetime.date.today()
    cursor = today if today in days else (today - datetime.timedelta(days=1) if (today - datetime.timedelta(days=1)) in days else None)
    current = 0
    while cursor and cursor in days:
        current += 1
        cursor -= datetime.timedelta(days=1)
    return current, best


def user_metrics(user_id):
    metrics = {'tracks': get_stats(user_id), 'streak': streaks(user_id)[0]}
    artists = set()
    for (query,) in db("SELECT query FROM history WHERE user_id = ?", (user_id,), "all"):
        if query and " - " in query:
            artists.add(first_artist(query.split(" - ", 1)[0]).lower())
    metrics['artists'] = len(artists)
    playlists = user_playlists(user_id)
    metrics['playlists'] = len(playlists)
    metrics['pltracks'] = max([p[2] for p in playlists], default=0)
    for key, value in db("SELECT key, value FROM counters WHERE user_id = ?", (user_id,), "all"):
        metrics[key] = value
    return metrics


def check_achievements(user_id, chat_id):
    """Выдаёт новые достижения и пишет об этом человеку."""
    try:
        metrics = user_metrics(user_id)
        have = {r[0] for r in db("SELECT code FROM achievements WHERE user_id = ?", (user_id,), "all")}
        fresh = [a for a in ACHIEVEMENTS if a[0] not in have and metrics.get(a[2], 0) >= a[3]]
        if not fresh:
            return
        lang = get_lang(user_id)
        for code, *_ in fresh:
            db("INSERT OR IGNORE INTO achievements (user_id, code, ts) VALUES (?, ?, ?)", (user_id, code, now_str()))
        items = "\n".join(f"{emoji} <b>{tl(lang, 'a_' + code)}</b>" for code, emoji, _, _ in fresh)
        target = chat_id if chat_id > 0 else user_id     # в группах не засоряем чат
        bot.send_message(target, tl(lang, 'ach_new', items=items), parse_mode='HTML')
    except Exception as e:
        print(f"[ДОСТИЖЕНИЯ] {e}")


def achievements_view(user_id):
    lang = get_lang(user_id)
    metrics = user_metrics(user_id)
    have = {r[0] for r in db("SELECT code FROM achievements WHERE user_id = ?", (user_id,), "all")}
    current, best = streaks(user_id)
    lines = [tl(lang, 'ach_title', done=len(have), total=len(ACHIEVEMENTS), streak=current, best=best)]
    for code, emoji, metric, goal in ACHIEVEMENTS:
        desc = tl(lang, METRIC_TEXT[metric], n=goal)
        if code in have:
            lines.append(f"✅ {emoji} <b>{tl(lang, 'a_' + code)}</b>\n      {desc}")
        else:
            value = min(metrics.get(metric, 0), goal)
            lines.append(f"🔒 {emoji} {tl(lang, 'a_' + code)}\n      {desc} ({value}/{goal})")
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(tl(lang, 'back'), callback_data="profile_back"))
    return "\n".join(lines), markup
