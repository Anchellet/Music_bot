"""Музыкальная викторина: угадай песню по 30-секундному отрывку. Группы и личные чаты, автовикторины по расписанию."""
import itertools
import random
import threading
import time
from io import BytesIO

import requests
from telebot import types

from achievements import bump
from artists import HTTP_HEADERS, deezer
from config import (QUIZ_ENABLED, QUIZ_FREQUENCIES, QUIZ_ROUND_SEC, QUIZ_SERIES, bot, quiz_active, quiz_rounds)
from database import (add_quiz_points, db, get_chat_settings, get_lang, quiz_top, set_chat_settings, touch_chat, add_user)
from errors import report_error
from helpers import _norm, h, safe_edit, short
from playlists import is_chat_admin
from search import search_music
from texts import tl

quiz_lock = threading.Lock()
pool_lock = threading.Lock()
_pool = {'ts': 0.0, 'tracks': []}
_round_ids = itertools.count(1)
_last_manual = {}               # chat_id -> время последнего ручного запуска (защита от спама в группах)
MANUAL_COOLDOWN_SEC = 60
POOL_TTL_SEC = 6 * 3600


# =====================================================================
#  ВОПРОСЫ: только известные песни
# =====================================================================
def _track_item(raw):
    artist = (raw.get('artist') or {}).get('name')
    title = raw.get('title_short') or raw.get('title')
    if not raw.get('id') or not artist or not title or not raw.get('preview'):
        return None
    return {'id': raw['id'], 'title': title.strip(), 'artist': artist.strip(),
            'rank': raw.get('rank') or 0, 'preview': raw['preview']}


def _matches(query, item):
    """Поиск Deezer нечёткий: оставляем результат, только если он похож на запрос."""
    q = set(_norm(query).split())
    artist, title = set(_norm(item['artist']).split()), set(_norm(item['title']).split())
    if not q or not title:
        return False
    return len(title & q) / len(title) >= 0.6 and bool(artist & q)


def load_pool():
    """Известные треки: чарты Deezer по жанрам + любимые песни аудитории самого бота. Кэш на 6 часов."""
    with pool_lock:
        if time.time() - _pool['ts'] < POOL_TTL_SEC and len(_pool['tracks']) >= 12:
            return _pool['tracks']
        found = {}
        for genre in (0, 132, 116, 152, 113, 165):               # общий чарт, поп, рэп, рок, танцевальная, R&B
            try:
                for raw in deezer(f'/chart/{genre}/tracks', limit=50).get('data') or []:
                    item = _track_item(raw)
                    if item:
                        found[item['id']] = item
            except Exception as e:
                print(f"[ВИКТОРИНА ЧАРТ {genre}] {e}")
        tracks = sorted(found.values(), key=lambda t: t['rank'], reverse=True)[:150]
        have = {t['id'] for t in tracks}
        liked = db("SELECT query, COUNT(*) FROM history WHERE query LIKE '% - %' GROUP BY query ORDER BY COUNT(*) DESC LIMIT 40",
                   fetch="all")
        for query, _ in liked:
            try:
                data = deezer('/search', q=query.replace(' - ', ' '), limit=1).get('data') or []
                item = _track_item(data[0]) if data else None
                if item and item['id'] not in have and _matches(query, item):
                    tracks.append(item)
                    have.add(item['id'])
            except Exception as e:
                print(f"[ВИКТОРИНА ПОИСК] {e}")
        if len(tracks) >= 12:
            _pool['ts'], _pool['tracks'] = time.time(), tracks
        return tracks


def make_question():
    pool = load_pool()
    if len(pool) < 8:
        raise RuntimeError("мало известных треков для викторины")
    for _ in range(5):
        answer = random.choice(pool)
        others = [t for t in pool if t['artist'] != answer['artist'] and _norm(t['title']) != _norm(answer['title'])]
        random.shuffle(others)
        picked, artists = [], {answer['artist']}
        for t in others:
            if t['artist'] not in artists:
                picked.append(t)
                artists.add(t['artist'])
            if len(picked) == 3:
                break
        if len(picked) < 3:
            continue
        options = picked + [answer]
        random.shuffle(options)
        try:
            preview = deezer(f"/track/{answer['id']}").get('preview') or answer['preview']   # у ссылок Deezer короткий срок жизни
        except Exception:
            preview = answer['preview']
        audio = requests.get(preview, headers=HTTP_HEADERS, timeout=15).content
        if len(audio) < 20000:
            continue
        return {'answer': answer, 'options': options, 'answer_idx': options.index(answer), 'audio': audio}
    raise RuntimeError("не получилось подготовить вопрос викторины")


def _label(track):
    return f"{track['artist']} — {track['title']}"


# =====================================================================
#  РАУНД
# =====================================================================
def _display_name(user, lang):
    return (user.first_name or user.username or tl(lang, 'qz_player'))[:30]


def start_round(chat_id, lang, series=None):
    """Отправляет вопрос. Возвращает 'ok' или 'active', если в чате уже идёт раунд."""
    with quiz_lock:
        if chat_id in quiz_active:
            return 'active'
        quiz_active[chat_id] = 0
    try:
        question = make_question()
        round_id = next(_round_ids)
        text = (tl(lang, 'qz_question_series', n=series['done'] + 1, total=series['total'], sec=QUIZ_ROUND_SEC)
                if series else tl(lang, 'qz_question', sec=QUIZ_ROUND_SEC))
        markup = types.InlineKeyboardMarkup()
        for i, track in enumerate(question['options']):
            markup.add(types.InlineKeyboardButton(short(_label(track), 45), callback_data=f"qz_{round_id}_{i}"))
        audio = BytesIO(question['audio'])
        audio.name = "quiz.mp3"
        try:
            sent = bot.send_voice(chat_id, audio, caption=text, parse_mode='HTML', reply_markup=markup)
        except Exception as e:
            print(f"[ВИКТОРИНА] голосовым не вышло, шлю аудио: {e}")
            audio.seek(0)
            sent = bot.send_audio(chat_id, audio, caption=text, parse_mode='HTML', reply_markup=markup,
                                  title="???", performer="???")
    except Exception:
        with quiz_lock:
            quiz_active.pop(chat_id, None)
        raise
    state = {'chat_id': chat_id, 'lang': lang, 'options': question['options'], 'answer_idx': question['answer_idx'],
             'answer': question['answer'], 'message_id': sent.message_id, 'answered': set(), 'done': False,
             'lock': threading.Lock(), 'series': series, 'private': chat_id > 0, 'ts': time.time()}
    quiz_rounds[round_id] = state
    with quiz_lock:
        quiz_active[chat_id] = round_id
    timer = threading.Timer(QUIZ_ROUND_SEC, finish_round, args=(round_id, 'timeout'))
    timer.daemon = True
    state['timer'] = timer
    timer.start()
    for old in [r for r, s in quiz_rounds.items() if time.time() - s['ts'] > 3600]:   # забываем старые раунды
        quiz_rounds.pop(old, None)
    return 'ok'


def finish_round(round_id, reason, winner=None):
    state = quiz_rounds.get(round_id)
    if not state:
        return
    with state['lock']:
        if state['done']:
            return
        state['done'] = True
    state['timer'].cancel()
    chat_id, lang, series = state['chat_id'], state['lang'], state['series']
    with quiz_lock:
        if quiz_active.get(chat_id) == round_id:
            quiz_active.pop(chat_id, None)
    label = h(_label(state['answer']))
    if reason == 'correct':
        points = 1 if state['private'] else 3
        name = _display_name(winner, lang)
        add_quiz_points(chat_id, winner.id, name, points)
        text = (tl(lang, 'qz_right_private', answer=label) if state['private']
                else tl(lang, 'qz_win', name=h(name), pts=points, answer=label))
        if series:
            series['score'] += 1
    elif reason == 'wrong':
        text = tl(lang, 'qz_wrong_private', answer=label)
    else:
        text = tl(lang, 'qz_timeout', answer=label)
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(tl(lang, 'qz_download'), callback_data=f"qzdl_{round_id}"))
    try:
        bot.edit_message_caption(text, chat_id, state['message_id'], parse_mode='HTML', reply_markup=markup)
    except Exception as e:
        print(f"[ВИКТОРИНА] не обновить подпись: {e}")
        try:
            bot.send_message(chat_id, text, parse_mode='HTML', reply_markup=markup)
        except Exception as e2:
            print(f"[ВИКТОРИНА] {e2}")
    if reason == 'correct':
        try:
            bump(winner.id, 'quiz_correct', chat_id)
        except Exception as e:
            print(f"[ВИКТОРИНА ДОСТИЖЕНИЯ] {e}")
    if series:
        series['done'] += 1
        timer = threading.Timer(3.0, _series_step, args=(chat_id, lang, series))
        timer.daemon = True
        timer.start()


def _series_step(chat_id, lang, series):
    """Следующий вопрос игры в личном чате или итог."""
    if series['done'] < series['total']:
        try:
            start_round(chat_id, lang, series)
            return
        except Exception as e:
            print(f"[ВИКТОРИНА СЕРИЯ] {e}")
            report_error("Викторина: следующий вопрос", e)
            bot.send_message(chat_id, tl(lang, 'qz_fail'))
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(tl(lang, 'qz_btn_play'), callback_data="qs_play"),
               types.InlineKeyboardButton(tl(lang, 'qz_btn_top'), callback_data="qs_top"))
    bot.send_message(chat_id, tl(lang, 'qz_final', score=series['score'], total=series['total']),
                     parse_mode='HTML', reply_markup=markup)


def play_now(chat_id, user, lang):
    """Запуск по просьбе человека. Возвращает текст-подсказку, если запустить нельзя."""
    if not QUIZ_ENABLED:
        return tl(lang, 'qz_disabled')
    private = chat_id > 0
    if not private:
        wait = MANUAL_COOLDOWN_SEC - (time.time() - _last_manual.get(chat_id, 0))
        if wait > 0:
            return tl(lang, 'qz_cooldown', sec=int(wait) + 1)
    try:
        result = start_round(chat_id, lang, {'total': QUIZ_SERIES, 'done': 0, 'score': 0} if private else None)
    except Exception as e:
        print(f"[ВИКТОРИНА] {e}")
        report_error("Викторина: запуск", e)
        return tl(lang, 'qz_fail')
    if result == 'active':
        return tl(lang, 'qz_active')
    _last_manual[chat_id] = time.time()
    return None


# =====================================================================
#  НАСТРОЙКИ, РЕЙТИНГ
# =====================================================================
def panel_text(lang, settings):
    if settings['quiz_enabled']:
        status = tl(lang, 'qz_status_on', freq=tl(lang, 'qz_freq_text', n=settings['quiz_every']))
    else:
        status = tl(lang, 'qz_status_off')
    return tl(lang, 'qz_panel', status=status)


def panel_markup(lang, settings):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(tl(lang, 'qz_btn_play'), callback_data="qs_play"))
    markup.add(types.InlineKeyboardButton(tl(lang, 'qz_btn_auto_on' if settings['quiz_enabled'] else 'qz_btn_auto_off'),
                                          callback_data="qs_toggle"))
    markup.row(*[types.InlineKeyboardButton(("• " if hours == settings['quiz_every'] else "") + tl(lang, 'qz_hours', n=hours),
                                            callback_data=f"qs_freq_{hours}") for hours in QUIZ_FREQUENCIES])
    markup.add(types.InlineKeyboardButton(tl(lang, 'qz_btn_top'), callback_data="qs_top"))
    return markup


def show_panel(chat_id, user, edit_id=None):
    lang = get_lang(user.id)
    settings = get_chat_settings(chat_id)
    text, markup = panel_text(lang, settings), panel_markup(lang, settings)
    if edit_id:
        safe_edit(text, chat_id, edit_id, markup)
    else:
        bot.send_message(chat_id, text, parse_mode='HTML', reply_markup=markup)


def top_text(chat_id, user_id, lang):
    private = chat_id > 0
    rows = quiz_top(None if private else chat_id, 10)
    if not rows:
        return tl(lang, 'qz_top_empty')
    medals = ["🥇", "🥈", "🥉"]
    lines = [tl(lang, 'qz_top_title'), ""]
    for i, (uid, name, points, wins) in enumerate(rows):
        mark = medals[i] if i < 3 else f"{i + 1}."
        you = " ← ты" if uid == user_id and lang == 'ru' else (" ← you" if uid == user_id else "")
        lines.append(f"{mark} {h(name or tl(lang, 'qz_player'))} — {points}{you}")
    if private:
        own = db("SELECT COALESCE(SUM(points), 0), COALESCE(SUM(wins), 0) FROM quiz_scores WHERE user_id = ?", (user_id,), "one")
        lines.append("\n" + tl(lang, 'qz_you', points=own[0], wins=own[1]))
    return "\n".join(lines)


# =====================================================================
#  КНОПКИ
# =====================================================================
def handle_quiz_callback(call, data):
    """Кнопки викторины. Всегда сами отвечают на нажатие (чтобы показать всплывающую подсказку). True, если это наша кнопка."""
    if not data.startswith(("qz_", "qzdl_", "qs_")) or call.message is None:
        return False
    user = call.from_user
    lang = get_lang(user.id)
    chat_id, message_id = call.message.chat.id, call.message.message_id

    def popup(text=None, alert=False):
        try:
            bot.answer_callback_query(call.id, text, show_alert=alert)
        except Exception:
            pass

    if data.startswith("qzdl_"):
        state = quiz_rounds.get(int(data.split("_")[1]))
        popup()
        if state:
            threading.Thread(target=search_music, args=(call.message, f"{state['answer']['artist']} {state['answer']['title']}"),
                             kwargs={'search_type': "Викторина", 'user': user}, daemon=True).start()
        return True

    if data.startswith("qz_"):
        _, round_id, index = data.split("_")
        state = quiz_rounds.get(int(round_id))
        if not state or state['done']:
            popup(tl(lang, 'qz_over'))
            return True
        with state['lock']:
            if user.id in state['answered']:
                popup(tl(lang, 'qz_already'))
                return True
            state['answered'].add(user.id)
        if int(index) == state['answer_idx']:
            popup(tl(lang, 'qz_correct_popup'))
            finish_round(int(round_id), 'correct', winner=user)
        elif state['private']:
            popup()
            finish_round(int(round_id), 'wrong')
        else:
            popup(tl(lang, 'qz_wrong_popup'))
        return True

    # --- настройки и действия панели ---
    group = chat_id < 0
    if data == "qs_play":
        hint = play_now(chat_id, user, lang)
        popup(hint)
        return True
    if data == "qs_top":
        popup()
        bot.send_message(chat_id, top_text(chat_id, user.id, lang), parse_mode='HTML')
        return True
    if group and not is_chat_admin(chat_id, user.id):
        popup(tl(lang, 'qz_only_admins'), alert=True)
        return True
    settings = get_chat_settings(chat_id)
    if data == "qs_toggle":
        enabled = 0 if settings['quiz_enabled'] else 1
        set_chat_settings(chat_id, quiz_enabled=enabled, quiz_next=time.time() + settings['quiz_every'] * 3600,
                          lang=lang, fails=0)
    elif data.startswith("qs_freq_"):
        hours = int(data.split("_")[2])
        if hours in QUIZ_FREQUENCIES:
            set_chat_settings(chat_id, quiz_every=hours, quiz_next=time.time() + hours * 3600, lang=lang)
    popup()
    show_panel(chat_id, user, edit_id=message_id)
    return True


# =====================================================================
#  КОМАНДЫ
# =====================================================================
def _addressed_to_me(message):
    from config import BOT_USERNAME
    first = (message.text or "").split()[0] if message.text else ""
    return not ('@' in first and first.split('@', 1)[1].lower() != BOT_USERNAME.lstrip('@').lower())


@bot.message_handler(commands=['quiz'])
def quiz_command(message):
    user = message.from_user
    if user is None or not _addressed_to_me(message):
        return
    add_user(user.id, user.username, user.language_code)
    touch_chat(message.chat)
    lang = get_lang(user.id)
    if message.chat.type == 'private':
        show_panel(message.chat.id, user)
        return
    hint = play_now(message.chat.id, user, lang)
    if hint:
        bot.reply_to(message, hint)


@bot.message_handler(commands=['quizsettings'])
def quiz_settings_command(message):
    user = message.from_user
    if user is None or not _addressed_to_me(message):
        return
    add_user(user.id, user.username, user.language_code)
    touch_chat(message.chat)
    show_panel(message.chat.id, user)


@bot.message_handler(commands=['quiztop'])
def quiz_top_command(message):
    user = message.from_user
    if user is None or not _addressed_to_me(message):
        return
    add_user(user.id, user.username, user.language_code)
    touch_chat(message.chat)
    bot.send_message(message.chat.id, top_text(message.chat.id, user.id, get_lang(user.id)), parse_mode='HTML')


# =====================================================================
#  АВТОВИКТОРИНЫ ПО РАСПИСАНИЮ
# =====================================================================
def quiz_tick():
    if not QUIZ_ENABLED:
        return
    now = time.time()
    due = db("SELECT chat_id, quiz_every, lang, fails FROM chat_settings WHERE quiz_enabled = 1 AND quiz_next <= ?", (now,), "all")
    for chat_id, every, lang, fails in due:
        set_chat_settings(chat_id, quiz_next=now + every * 3600 + random.randint(0, 300))
        try:
            start_round(chat_id, lang or 'ru')
            if fails:
                set_chat_settings(chat_id, fails=0)
        except RuntimeError as e:
            print(f"[АВТОВИКТОРИНА] {e}")                      # музыкальный сервис недоступен: попробуем в следующий раз
            report_error("Автовикторина: вопрос", e)
        except Exception as e:
            print(f"[АВТОВИКТОРИНА] {chat_id}: {e}")
            if fails + 1 >= 3:                                  # чат недоступен (бота удалили или заблокировали)
                set_chat_settings(chat_id, quiz_enabled=0, fails=0)
            else:
                set_chat_settings(chat_id, fails=fails + 1)
        time.sleep(1)


def quiz_scheduler():
    time.sleep(90)
    try:
        load_pool()                                             # прогрев: первый вопрос не будет ждать загрузки чартов
    except Exception as e:
        print(f"[ВИКТОРИНА ПРОГРЕВ] {e}")
    while True:
        try:
            quiz_tick()
        except Exception as e:
            print(f"[ВИКТОРИНА] {e}")
            report_error("Планировщик викторины", e)
        time.sleep(60)
