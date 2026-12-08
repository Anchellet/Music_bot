"""Музыкальная викторина: угадай песню по 30-секундному отрывку. Группы и личные чаты, автовикторины по расписанию."""
import datetime
import itertools
import json
import random
import re
import threading
import time
from io import BytesIO

import requests
from telebot import types

from achievements import bump, check_achievements
from artists import HTTP_HEADERS, deezer
from config import QUIZ_ENABLED, QUIZ_FREQUENCIES, bot, pool, quiz_active, quiz_rounds
from database import (add_counter, add_quiz_points, add_user, db, get_chat_settings, get_kv, get_lang, quiz_top, season_bounds,
                      season_key, season_place, season_top, set_chat_settings, set_kv, touch_chat)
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

# --- уровни сложности ---
LEVELS = ('easy', 'medium', 'hard')
LEVEL_SEC = {'easy': 75, 'medium': 60, 'hard': 45}                    # время на ответ
PRIVATE_SERIES = {'easy': 5, 'medium': 7, 'hard': 10}                 # вопросов в игре в личном чате
GROUP_SERIES = {'easy': 3, 'medium': 5, 'hard': 7}                    # вопросов в игре в группе
LEVEL_POINTS = {'easy': (1, 2), 'medium': (1, 3), 'hard': (2, 5)}     # очки за верный ответ: (личный чат, группа)
VOTE_SEC = 20                                                         # сколько длится голосование за сложность
quiz_votes = {}                 # chat_id -> идущее голосование
POOL_TTL_SEC = 6 * 3600


# =====================================================================
#  ВОПРОСЫ: известные песни, которые слушает русскоязычная и украинская аудитория
# =====================================================================
# Вопросы строятся из самых популярных песен этих исполнителей, из чартов Apple Music (Россия и Украина)
# и из того, что чаще всего скачивают пользователи самого бота. Мировые хиты добавляются в небольшом количестве.
RU_ARTISTS = [
    "Баста", "Монеточка", "Макс Корж", "Скриптонит", "Miyagi & Эндшпиль", "Мот", "Егор Крид", "Тима Белорусских",
    "Клава Кока", "Нюша", "Zivert", "Artik & Asti", "Rauf & Faik", "Люся Чеботина", "Ёлка", "Полина Гагарина",
    "Дима Билан", "Сергей Лазарев", "Земфира", "Сплин", "Кино", "ДДТ", "Ленинград", "Мумий Тролль", "Би-2",
    "Нойз МС", "Oxxxymiron", "Jony", "HammAli & Navai", "Элджей", "Макс Барских", "Руки Вверх", "Мальбэк",
    "Anna Asti", "ЛСП", "MORGENSHTERN", "Feduk", "Каста", "Любэ", "Агата Кристи", "Наутилус Помпилиус", "Алиса",
    "Сурганова и Оркестр", "Нервы", "Грибы", "Ваня Дмитриенко", "Витя АК", "Мари Краймбрери", "Лолита", "Градусы",
    "Little Big", "Т-killah", "Три дня дождя", "Вера Брежнева", "Время и Стекло", "Dabro", "Мираж", "Принцесса Алина",
    "Полина Гагарина", "Мияги", "Andro", "Скриптонит", "Король и Шут", "Сектор Газа", "Гражданская оборона",
    "Звери", "Танцы Минус", "Ария", "Чайф", "Машина времени", "Pharaoh", "Элджей", "Aarne", "Хлеб", "TIKHIY",
]
UA_ARTISTS = [
    "Океан Ельзи", "Антитіла", "KALUSH", "Kalush Orchestra", "MONATIK", "Jamala", "Тіна Кароль", "Скрябін", "Бумбокс",
    "Артем Пивоваров", "Христина Соловій", "alyona alyona", "Dzidzio", "The Hardkiss", "ONUKA", "Go_A", "KAZKA",
    "Pianoбой", "SadSvit", "Latexfauna", "MamaRika", "Tvorchi", "Vivienne Mort", "DOROFEEVA", "Ivan Dorn", "LOBODA",
    "Потап и Настя", "Воплі Відоплясова", "Друга Ріка", "Тартак", "Гайтана", "Один в каное", "Ірина Білик",
    "Руслана", "Бумбокс", "Макс Барських", "NK", "Julia Sanina", "Michelle Andrade",
]
WORLD_ARTISTS = [
    "Imagine Dragons", "Coldplay", "Dua Lipa", "The Weeknd", "Ed Sheeran", "Billie Eilish", "Rihanna", "Eminem",
    "Linkin Park", "Queen", "Maroon 5", "Shakira", "Adele", "Bruno Mars", "Måneskin", "Lana Del Rey", "Post Malone",
    "Ariana Grande", "Taylor Swift", "David Guetta", "Calvin Harris", "Avicii", "Michael Jackson", "Nirvana", "Metallica",
]
ARTIST_WEIGHT = {'ru': 4.0, 'ua': 4.0, 'world': 1.0}       # вес группы при выборе вопроса
POSITION_WEIGHT = (1.0, 0.85, 0.7, 0.5)                    # главный хит исполнителя выпадает чаще
CHART_WEIGHT, AUDIENCE_WEIGHT = 5.0, 3.0
ARTIST_TTL, TRACK_TTL, CHART_TTL = 7 * 86400, 30 * 86400, 86400
CHART_COUNTRIES = (('ru', 'ru'), ('ua', 'ua'))             # (страна в Apple Music, группа в пуле)
# ремиксы, ускоренные версии, каверы, караоке и подобное: такие версии мало кто узнаёт
# версии, которые мало кто узнаёт, ищем и в самом названии (ремиксы, ускоренные), а слова вроде live/edit/cover
# считаем плохими только в пометках («(Live)», «- Radio Edit»), чтобы не терять настоящие песни вроде «Live Forever»
BAD_TITLE_RE = re.compile(r"\b(remix|rmx|slowed|sped\s?up|speed\s?up|nightcore|karaoke|bass\s?boosted|ремикс|ремікс|кавер|караоке|"
                          r"ускорен\w*|замедлен\w*)\b", re.IGNORECASE)
BAD_NOTE_RE = re.compile(r"\b(live|edit|version|cover|acoustic|instrumental|mashup|reverb|8d|минус|инструментал|версия|версія)\b", re.IGNORECASE)
NOTE_RE = re.compile(r"[\(\[][^)\]]*[\)\]]|\s[-–—]\s.*$")


def _bad_title(*titles):
    for title in titles:
        if not title:
            continue
        if BAD_TITLE_RE.search(title) or any(BAD_NOTE_RE.search(note) for note in NOTE_RE.findall(title)):
            return True
    return False
CYRILLIC_RE = re.compile(r"[а-яёіїєґ]", re.IGNORECASE)


def _cache_get(key, ttl):
    row = db("SELECT data, ts FROM quiz_cache WHERE key = ?", (key,), "one")
    if row and time.time() - row[1] < ttl:
        try:
            return json.loads(row[0])
        except ValueError:
            return None
    return None


def _cache_set(key, data):
    db("INSERT OR REPLACE INTO quiz_cache (key, data, ts) VALUES (?, ?, ?)", (key, json.dumps(data, ensure_ascii=False), time.time()))


def _track_item(raw):
    artist = (raw.get('artist') or {}).get('name')
    title = raw.get('title_short') or raw.get('title')
    if not raw.get('id') or not artist or not title or not raw.get('preview'):
        return None
    title = title.strip()
    if _bad_title(title, raw.get('title')) or len(title) > 60:
        return None
    return {'id': raw['id'], 'title': title, 'artist': artist.strip(), 'rank': raw.get('rank') or 0, 'preview': raw['preview']}


def _matches(query, item):
    """Поиск Deezer нечёткий: оставляем результат, только если он похож на запрос."""
    q = set(_norm(query).split())
    artist, title = set(_norm(item['artist']).split()), set(_norm(item['title']).split())
    if not q or not title:
        return False
    return len(title & q) / len(title) >= 0.6 and bool(artist & q)


def _pick_artist(name, candidates):
    want = _norm(name)
    for item in candidates:
        if _norm(item.get('name')) == want:
            return item
    for item in candidates:                                   # «Miyagi & Эндшпиль» против «Miyagi & Endshpiel»
        got = _norm(item.get('name'))
        if want and (want in got or got in want) and got:
            return item
    return None


def _artist_tracks(name, group):
    """Главные песни исполнителя из Deezer (кэш в базе на неделю)."""
    cached = _cache_get(f"artist:{name}", ARTIST_TTL)
    if cached is None:
        try:
            artist = _pick_artist(name, deezer('/search/artist', q=name, limit=5).get('data') or [])
            tracks = []
            if artist:
                for raw in deezer(f"/artist/{artist['id']}/top", limit=15).get('data') or []:
                    item = _track_item(raw)
                    if item and (raw.get('artist') or {}).get('id') == artist['id']:        # без чужих песен (feat.)
                        tracks.append(item)
                    if len(tracks) >= len(POSITION_WEIGHT):
                        break
            cached = tracks
            _cache_set(f"artist:{name}", cached)
        except Exception as e:
            print(f"[ВИКТОРИНА ИСПОЛНИТЕЛЬ {name}] {e}")
            return []
    return [dict(t, group=group, weight=ARTIST_WEIGHT[group] * POSITION_WEIGHT[i]) for i, t in enumerate(cached)]


def _resolve(query, group, weight):
    """«Исполнитель - название» -> песня Deezer (кэш в базе; отрицательный результат тоже запоминаем)."""
    cached = _cache_get(f"track:{query}", TRACK_TTL)
    if cached is None:
        try:
            data = deezer('/search', q=query.replace(' - ', ' '), limit=3).get('data') or []
            cached = []
            for raw in data:
                item = _track_item(raw)
                if item and _matches(query, item):
                    cached = [item]
                    break
            _cache_set(f"track:{query}", cached)
        except Exception as e:
            print(f"[ВИКТОРИНА ПОИСК {query}] {e}")
            return []
    return [dict(t, group=group, weight=weight) for t in cached]


def _apple_chart(country, group):
    """Самые популярные песни Apple Music в стране: именно их сейчас слушают."""
    cached = _cache_get(f"chart:{country}", CHART_TTL)
    if cached is None:
        try:
            url = f"https://rss.applemarketingtools.com/api/v2/{country}/music/most-played/40/songs.json"
            data = requests.get(url, headers=HTTP_HEADERS, timeout=10).json()
            cached = [{'artist': r['artistName'], 'title': r['name']} for r in data['feed']['results']]
            _cache_set(f"chart:{country}", cached)
        except Exception as e:
            print(f"[ВИКТОРИНА ЧАРТ {country}] {e}")
            return []
    found = []
    for songs in pool.map(lambda r: _resolve(f"{r['artist']} - {r['title']}", group, CHART_WEIGHT), cached):
        found += songs
    return found


def _audience_tracks():
    """Что чаще всего скачивают в самом боте (больше разных людей — выше вес)."""
    rows = db("SELECT query, COUNT(DISTINCT user_id), COUNT(*) FROM history WHERE query LIKE '% - %' "
              "GROUP BY query ORDER BY COUNT(DISTINCT user_id) DESC, COUNT(*) DESC LIMIT 60", fetch="all")
    found = []
    for songs in pool.map(lambda row: _resolve(row[0], 'audience', AUDIENCE_WEIGHT + min(row[1], 5)), rows):
        found += songs
    return found


def load_pool():
    """Пул вопросов: [{'id', 'title', 'artist', 'preview', 'group', 'weight'}]. Пересобирается раз в 6 часов, основное берётся из кэша в базе."""
    with pool_lock:
        if time.time() - _pool['ts'] < POOL_TTL_SEC and len(_pool['tracks']) >= 12:
            return _pool['tracks']
        found = {}

        def add(items):
            for item in items:
                known = found.get(item['id'])
                if not known or item['weight'] > known['weight']:
                    found[item['id']] = item

        for group, names in (('ru', RU_ARTISTS), ('ua', UA_ARTISTS), ('world', WORLD_ARTISTS)):
            for songs in pool.map(lambda n: _artist_tracks(n, group), dict.fromkeys(names)):
                add(songs)
        for country, group in CHART_COUNTRIES:
            add(_apple_chart(country, group))
        add(_audience_tracks())
        tracks = list(found.values())
        if len(tracks) >= 12:
            _pool['ts'], _pool['tracks'] = time.time(), tracks
            try:
                db("DELETE FROM quiz_cache WHERE ts < ?", (time.time() - 60 * 86400,))
            except Exception:
                pass
        return tracks


def _script(track):
    return 'cyr' if CYRILLIC_RE.search(track['artist'] + track['title']) else 'lat'


def _weighted_sample(candidates, count):
    """Выбор без повторов с учётом веса (чем популярнее, тем вероятнее), исполнители разные."""
    ranked = sorted(candidates, key=lambda t: random.random() ** (1.0 / max(t['weight'], 0.01)), reverse=True)
    picked, artists = [], set()
    for track in ranked:
        if track['artist'] not in artists:
            picked.append(track)
            artists.add(track['artist'])
        if len(picked) == count:
            break
    return picked


def _itunes_preview(artist, title):
    """Запасной источник 30-секундного отрывка: iTunes (если у Deezer нет превью)."""
    for country in ('RU', 'UA'):
        data = requests.get("https://itunes.apple.com/search", params={'term': f"{artist} {title}", 'entity': 'song', 'limit': 5,
                                                                        'country': country}, headers=HTTP_HEADERS, timeout=10).json()
        for raw in data.get('results') or []:
            item = {'artist': raw.get('artistName', ''), 'title': raw.get('trackName', '')}
            if raw.get('previewUrl') and _matches(f"{artist} {title}", item):
                return raw['previewUrl']
    return None


def _download_preview(track):
    """(байты, расширение) 30-секундного отрывка или None."""
    try:
        url = deezer(f"/track/{track['id']}").get('preview') or track['preview']      # у ссылок Deezer короткий срок жизни
    except Exception:
        url = track['preview']
    for source in (url, None):
        try:
            if source is None:
                source = _itunes_preview(track['artist'], track['title'])
                if not source:
                    return None
            audio = requests.get(source, headers=HTTP_HEADERS, timeout=15).content
            if len(audio) >= 20000:
                return audio, ('m4a' if '.m4a' in source.split('?')[0] else 'mp3')
        except Exception as e:
            print(f"[ВИКТОРИНА ОТРЫВОК] {e}")
    return None


def _level_candidates(tracks, level):
    """Из каких песен выбираем ответ: лёгкий уровень — самые популярные (по рангу Deezer), сложный — менее известные."""
    ranks = sorted(t.get('rank') or 0 for t in tracks)
    if level == 'easy':
        cut = ranks[int(len(ranks) * 0.55)]
        found = [t for t in tracks if (t.get('rank') or 0) >= cut]
    elif level == 'hard':
        cut = ranks[int(len(ranks) * 0.45)]
        found = [t for t in tracks if (t.get('rank') or 0) < cut]
    else:
        found = tracks
    return found if len(found) >= 12 else tracks


def make_question(level='medium'):
    tracks = load_pool()
    if len(tracks) < 8:
        raise RuntimeError("мало известных треков для викторины")
    candidates = _level_candidates(tracks, level)
    weights = [t['weight'] for t in candidates]
    for _ in range(8):
        answer = random.choices(candidates, weights=weights)[0]
        others = [t for t in tracks if t['artist'] != answer['artist'] and _norm(t['title']) != _norm(answer['title'])]
        same = [t for t in others if _script(t) == _script(answer)]       # у кириллической песни и варианты кириллические
        if level == 'hard':                                                # на сложном варианты из той же «среды»: русские к русским и т. д.
            close = [t for t in same if t.get('group') == answer.get('group')]
            if len({t['artist'] for t in close}) >= 6:
                same = close
        picked = _weighted_sample(same if len({t['artist'] for t in same}) >= 6 else others, 3)
        if len(picked) < 3:
            continue
        options = picked + [answer]
        random.shuffle(options)
        downloaded = _download_preview(answer)
        if not downloaded:
            continue
        return {'answer': answer, 'options': options, 'answer_idx': options.index(answer),
                'audio': downloaded[0], 'ext': downloaded[1]}
    raise RuntimeError("не получилось подготовить вопрос викторины")


def _label(track):
    return f"{track['artist']} — {track['title']}"


# =====================================================================
#  РАУНД
# =====================================================================
def get_level(chat_id):
    """Сложность чата: easy / medium / hard, а для групп ещё 'vote' (голосование перед игрой)."""
    value = get_kv(f"quiz_level_{chat_id}", 'medium')
    if value in LEVELS or (value == 'vote' and chat_id < 0):
        return value
    return 'medium'


def series_len(chat_id, level):
    return (PRIVATE_SERIES if chat_id > 0 else GROUP_SERIES)[level]


def level_name(lang, level):
    return tl(lang, f'qz_lvl_{level}')


def _display_name(user, lang):
    return (user.first_name or user.username or tl(lang, 'qz_player'))[:30]


def start_round(chat_id, lang, series=None, level='medium', reserved=False):
    """Отправляет вопрос. Возвращает 'ok' или 'active', если в чате уже идёт игра.
    reserved=True: чат уже занят нами (идёт игра из серии или закончилось голосование), повторно не проверяем."""
    with quiz_lock:
        if chat_id in quiz_active and not reserved:
            return 'active'
        quiz_active[chat_id] = 0
    try:
        level = series['level'] if series else level
        sec = LEVEL_SEC[level]
        question = make_question(level)
        round_id = next(_round_ids)
        text = (tl(lang, 'qz_question_series', n=series['done'] + 1, total=series['total'], sec=sec)
                if series else tl(lang, 'qz_question', sec=sec))
        text = f"{level_name(lang, level)}\n{text}"
        markup = types.InlineKeyboardMarkup()
        for i, track in enumerate(question['options']):
            markup.add(types.InlineKeyboardButton(short(_label(track), 45), callback_data=f"qz_{round_id}_{i}"))
        audio = BytesIO(question['audio'])
        audio.name = f"quiz.{question['ext']}"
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
             'lock': threading.Lock(), 'series': series, 'private': chat_id > 0, 'ts': time.time(), 'level': level}
    quiz_rounds[round_id] = state
    with quiz_lock:
        quiz_active[chat_id] = round_id
    timer = threading.Timer(sec, finish_round, args=(round_id, 'timeout'))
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
    keep = bool(series) and series['done'] + 1 < series['total']        # серия продолжается: чат остаётся занятым
    with quiz_lock:
        if quiz_active.get(chat_id) == round_id:
            if keep:
                quiz_active[chat_id] = 0
            else:
                quiz_active.pop(chat_id, None)
    label = h(_label(state['answer']))
    if reason == 'correct':
        points = LEVEL_POINTS[state['level']][0 if state['private'] else 1]
        name = _display_name(winner, lang)
        add_quiz_points(chat_id, winner.id, name, points)
        text = (tl(lang, 'qz_right_private', answer=label) if state['private']
                else tl(lang, 'qz_win', name=h(name), pts=points, answer=label))
        if series:
            series['score'] += 1
            series['idle'] = 0
            if not state['private']:
                entry = series['scores'].setdefault(winner.id, [name, 0])
                entry[1] += 1
    elif reason == 'wrong':
        text = tl(lang, 'qz_wrong_private', answer=label)
    else:
        text = tl(lang, 'qz_timeout', answer=label)
        if series and not state['answered']:
            series['idle'] += 1                                          # никто не ответил: после двух таких вопросов игра останавливается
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


def _release(chat_id):
    with quiz_lock:
        if quiz_active.get(chat_id) == 0:
            quiz_active.pop(chat_id, None)


def _series_step(chat_id, lang, series):
    """Следующий вопрос игры или итог."""
    if series['done'] < series['total'] and series['idle'] < 2:
        try:
            start_round(chat_id, lang, series, reserved=True)
            return
        except Exception as e:
            print(f"[ВИКТОРИНА СЕРИЯ] {e}")
            report_error("Викторина: следующий вопрос", e)
            bot.send_message(chat_id, tl(lang, 'qz_fail'))
    _release(chat_id)
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(tl(lang, 'qz_btn_play'), callback_data="qs_play"),
               types.InlineKeyboardButton(tl(lang, 'qz_btn_top'), callback_data="qs_top"))
    if chat_id > 0:
        text = tl(lang, 'qz_final', score=series['score'], total=series['total'])
    elif series['scores']:
        medals = ["🥇", "🥈", "🥉"]
        ranked = sorted(series['scores'].values(), key=lambda item: -item[1])[:5]
        rows = "\n".join(f"{medals[i] if i < 3 else str(i + 1) + '.'} {h(name)} — {count}" for i, (name, count) in enumerate(ranked))
        text = tl(lang, 'qz_series_group_final', level=level_name(lang, series['level']), total=series['total'], rows=rows)
    else:
        text = tl(lang, 'qz_series_idle')
    bot.send_message(chat_id, text, parse_mode='HTML', reply_markup=markup)


def begin_game(chat_id, lang, level, auto=False, reserved=False):
    """Автовикторина — один вопрос, обычная игра — серия вопросов (число зависит от уровня и типа чата)."""
    series = None if auto else {'total': series_len(chat_id, level), 'done': 0, 'score': 0, 'level': level,
                                'scores': {}, 'idle': 0}
    return start_round(chat_id, lang, series, level, reserved)


def start_game(chat_id, lang, auto=False):
    """Запуск по уровню чата. В группе с режимом «голосование» сначала голосуют. Возвращает 'ok' или 'active'."""
    setting = get_level(chat_id)
    if setting == 'vote':
        return start_vote(chat_id, lang, auto)
    return begin_game(chat_id, lang, setting, auto)


# ---------- голосование за сложность (группы) ----------
def vote_markup(lang, votes):
    counts = {level: sum(1 for v in votes.values() if v == level) for level in LEVELS}
    markup = types.InlineKeyboardMarkup()
    markup.row(*[types.InlineKeyboardButton(level_name(lang, level) + (f" ({counts[level]})" if counts[level] else ""),
                                            callback_data=f"qv_{level}") for level in LEVELS])
    return markup


def start_vote(chat_id, lang, auto=False):
    with quiz_lock:
        if chat_id in quiz_active:
            return 'active'
        quiz_active[chat_id] = 0                                         # на время голосования чат занят
    try:
        text = tl(lang, 'qz_vote_title', sec=VOTE_SEC, e=GROUP_SERIES['easy'], m=GROUP_SERIES['medium'], h=GROUP_SERIES['hard'])
        sent = bot.send_message(chat_id, text, parse_mode='HTML', reply_markup=vote_markup(lang, {}))
    except Exception:
        _release(chat_id)
        raise
    quiz_votes[chat_id] = {'votes': {}, 'message_id': sent.message_id, 'lang': lang, 'auto': auto}
    timer = threading.Timer(VOTE_SEC, finish_vote, args=(chat_id,))
    timer.daemon = True
    timer.start()
    return 'ok'


def finish_vote(chat_id):
    vote = quiz_votes.pop(chat_id, None)
    if not vote:
        return
    lang, votes = vote['lang'], vote['votes']
    counts = {level: sum(1 for v in votes.values() if v == level) for level in LEVELS}
    top = max(counts.values())
    if top == 0:
        winner, text = 'medium', tl(lang, 'qz_vote_none', level=level_name(lang, 'medium'))
    else:
        winner = next(level for level in ('medium', 'easy', 'hard') if counts[level] == top)    # при ничьей предпочитаем средний
        text = tl(lang, 'qz_vote_result', level=level_name(lang, winner), e=counts['easy'], m=counts['medium'], h=counts['hard'])
    try:
        bot.edit_message_text(text, chat_id, vote['message_id'], parse_mode='HTML')
    except Exception as e:
        print(f"[ГОЛОСОВАНИЕ] {e}")
    try:
        begin_game(chat_id, lang, winner, vote['auto'], reserved=True)
    except Exception as e:
        print(f"[ГОЛОСОВАНИЕ СТАРТ] {e}")
        _release(chat_id)
        report_error("Викторина: запуск после голосования", e)
        try:
            bot.send_message(chat_id, tl(lang, 'qz_fail'))
        except Exception:
            pass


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
        result = start_game(chat_id, lang)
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
def panel_text(lang, settings, chat_id=None):
    if settings['quiz_enabled']:
        status = tl(lang, 'qz_status_on', freq=tl(lang, 'qz_freq_text', n=settings['quiz_every']))
    else:
        status = tl(lang, 'qz_status_off')
    if chat_id is not None:
        level = get_level(chat_id)
        status += "\n" + (tl(lang, 'qz_level_vote') if level == 'vote'
                          else tl(lang, 'qz_level_line', level=level_name(lang, level), n=series_len(chat_id, level)))
    return tl(lang, 'qz_panel', status=status)


def panel_markup(lang, settings, chat_id=None):
    markup = types.InlineKeyboardMarkup()
    markup.row(types.InlineKeyboardButton(tl(lang, 'qz_btn_play'), callback_data="qs_play"),
               types.InlineKeyboardButton(tl(lang, 'qz_btn_duel'), callback_data="du_new"))
    if chat_id is not None:
        current = get_level(chat_id)
        markup.row(*[types.InlineKeyboardButton(("• " if current == level else "") + level_name(lang, level),
                                                callback_data=f"qs_lvl_{level}") for level in LEVELS])
        if chat_id < 0:
            markup.add(types.InlineKeyboardButton(("• " if current == 'vote' else "") + tl(lang, 'qz_lvl_vote_btn'),
                                                  callback_data="qs_lvl_vote"))
    markup.add(types.InlineKeyboardButton(tl(lang, 'qz_btn_auto_on' if settings['quiz_enabled'] else 'qz_btn_auto_off'),
                                          callback_data="qs_toggle"))
    buttons = [types.InlineKeyboardButton(("• " if hours == settings['quiz_every'] else "") + tl(lang, 'qz_hours', n=hours),
                                          callback_data=f"qs_freq_{hours}") for hours in QUIZ_FREQUENCIES]
    for i in range(0, len(buttons), 4):
        markup.row(*buttons[i:i + 4])
    markup.add(types.InlineKeyboardButton(tl(lang, 'qz_btn_top'), callback_data="qs_top"))
    return markup


def show_panel(chat_id, user, edit_id=None):
    lang = get_lang(user.id)
    settings = get_chat_settings(chat_id)
    text, markup = panel_text(lang, settings, chat_id), panel_markup(lang, settings, chat_id)
    if edit_id:
        safe_edit(text, chat_id, edit_id, markup)
    else:
        bot.send_message(chat_id, text, parse_mode='HTML', reply_markup=markup)


def top_markup(lang, season=True):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(tl(lang, 'qz_btn_alltime') if season else tl(lang, 'qz_btn_season'),
                                          callback_data="qs_topa" if season else "qs_tops"))
    return markup


def top_text(chat_id, user_id, lang, season=True):
    """Рейтинг сезона (по умолчанию) или за всё время."""
    if not season:
        return _alltime_text(chat_id, user_id, lang)
    scope = None if chat_id > 0 else chat_id
    key = season_key()
    start, end = season_bounds(key)
    left = (end - datetime.date.today()).days + 1
    head = tl(lang, 'qz_season_title', period=f"{start:%d.%m}–{end:%d.%m}", left=tl(lang, 'qz_season_left', n=left))
    rows = season_top(scope, key, 10)
    if not rows:
        return head + "\n\n" + tl(lang, 'qz_season_empty')
    medals = ["🥇", "🥈", "🥉"]
    lines = [head, ""]
    for i, (uid, name, points, wins) in enumerate(rows):
        mark = medals[i] if i < 3 else f"{i + 1}."
        you = " ←" if uid == user_id else ""
        lines.append(f"{mark} {h(name or tl(lang, 'qz_player'))} — {points}{you}")
    place = season_place(user_id, scope, key)
    lines.append("\n" + (tl(lang, 'qz_season_you', place=place[0], points=place[1]) if place else tl(lang, 'qz_season_none')))
    return "\n".join(lines)


def _alltime_text(chat_id, user_id, lang):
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
    if not data.startswith(("qz_", "qzdl_", "qs_", "qv_")) or call.message is None:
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

    if data.startswith("qv_"):
        vote = quiz_votes.get(chat_id)
        level = data[3:]
        if not vote or level not in LEVELS:
            popup(tl(lang, 'qz_vote_over'))
            return True
        vote['votes'][user.id] = level
        popup(tl(lang, 'qz_vote_popup', level=level_name(lang, level)))
        try:
            bot.edit_message_reply_markup(chat_id, message_id, reply_markup=vote_markup(vote['lang'], vote['votes']))
        except Exception:
            pass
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
        bot.send_message(chat_id, top_text(chat_id, user.id, lang), parse_mode='HTML', reply_markup=top_markup(lang, True))
        return True
    if data in ("qs_tops", "qs_topa"):
        popup()
        season = data == "qs_tops"
        safe_edit(top_text(chat_id, user.id, lang, season), chat_id, message_id, top_markup(lang, season))
        return True
    if group and not is_chat_admin(chat_id, user.id):
        popup(tl(lang, 'qz_only_admins'), alert=True)
        return True
    settings = get_chat_settings(chat_id)
    if data == "qs_toggle":
        enabled = 0 if settings['quiz_enabled'] else 1
        set_chat_settings(chat_id, quiz_enabled=enabled, quiz_next=time.time() + settings['quiz_every'] * 3600,
                          lang=lang, fails=0)
    elif data.startswith("qs_lvl_"):
        value = data[7:]
        if value in LEVELS or (value == 'vote' and group):
            set_kv(f"quiz_level_{chat_id}", value)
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


@bot.message_handler(commands=['quizevery'])
def quiz_every_command(message):
    """Админ группы выбирает частоту автовикторин любым числом часов (или выключает их)."""
    user = message.from_user
    if user is None or not _addressed_to_me(message):
        return
    add_user(user.id, user.username, user.language_code)
    touch_chat(message.chat)
    lang = get_lang(user.id)
    chat_id = message.chat.id
    if chat_id < 0 and not is_chat_admin(chat_id, user.id):
        bot.reply_to(message, tl(lang, 'qz_only_admins'))
        return
    args = (message.text or "").split()[1:]
    if args and args[0].lower() in ("off", "0"):
        set_chat_settings(chat_id, quiz_enabled=0)
        bot.reply_to(message, tl(lang, 'qz_every_off'))
        return
    if not args or not args[0].isdigit() or not 1 <= int(args[0]) <= 72:
        bot.reply_to(message, tl(lang, 'qz_every_usage'))
        return
    hours = int(args[0])
    set_chat_settings(chat_id, quiz_enabled=1, quiz_every=hours, quiz_next=time.time() + hours * 3600, lang=lang, fails=0)
    bot.reply_to(message, tl(lang, 'qz_every_set', freq=tl(lang, 'qz_freq_text', n=hours)))


@bot.message_handler(commands=['quiztop'])
def quiz_top_command(message):
    user = message.from_user
    if user is None or not _addressed_to_me(message):
        return
    add_user(user.id, user.username, user.language_code)
    touch_chat(message.chat)
    lang = get_lang(user.id)
    bot.send_message(message.chat.id, top_text(message.chat.id, user.id, lang), parse_mode='HTML',
                     reply_markup=top_markup(lang, True))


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
            start_game(chat_id, lang or 'ru', auto=True)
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


# =====================================================================
#  СМЕНА СЕЗОНА: итоги в группах и личные сообщения игрокам
# =====================================================================
def announce_season(season):
    start, end = season_bounds(season)
    period = f"{start:%d.%m}–{end:%d.%m}"
    medals = ["🥇", "🥈", "🥉"]
    groups = db("SELECT DISTINCT chat_id FROM quiz_season_scores WHERE season = ? AND chat_id < 0 AND points > 0", (season,), "all")
    for (chat_id,) in groups:
        try:
            rows = season_top(chat_id, season, 3)
            if not rows:
                continue
            lang = get_chat_settings(chat_id)['lang'] or 'ru'
            rest = "".join(f"\n{medals[i]} {h(name or tl(lang, 'qz_player'))} — {points}" for i, (_, name, points, _) in enumerate(rows) if i)
            champ = rows[0]
            bot.send_message(chat_id, tl(lang, 'qz_season_end_group', period=period, name=h(champ[1] or tl(lang, 'qz_player')),
                                         points=champ[2], rest=("\n" + rest) if rest else ""), parse_mode='HTML')
            if len(season_top(chat_id, season, 2)) >= 2:           # чемпионство засчитываем, только если играл кто-то ещё
                add_counter(champ[0], 'quiz_champ')
                check_achievements(champ[0], chat_id)
        except Exception as e:
            print(f"[СЕЗОН ГРУППА {chat_id}] {e}")
        time.sleep(0.5)
    players = db("SELECT user_id, MAX(name), SUM(points) FROM quiz_season_scores WHERE season = ? AND chat_id > 0 "
                 "GROUP BY user_id HAVING SUM(points) > 0 ORDER BY SUM(points) DESC", (season,), "all")
    if not players:
        return
    champ = players[0]
    for place, (uid, name, points) in enumerate(players, 1):
        try:
            lang = get_lang(uid)
            bot.send_message(uid, tl(lang, 'qz_season_end_user', period=period, place=place, total=len(players), points=points,
                                     champ=h(champ[1] or tl(lang, 'qz_player'))), parse_mode='HTML')
        except Exception as e:
            print(f"[СЕЗОН ЛИЧНО {uid}] {e}")
        time.sleep(0.1)
    if len(players) >= 2:
        try:
            add_counter(champ[0], 'quiz_champ')
            check_achievements(champ[0], champ[0])
        except Exception as e:
            print(f"[СЕЗОН ЧЕМПИОН] {e}")


def check_season_rollover():
    """Первый запуск только запоминает сезон; при смене недели объявляет итоги прошлого сезона."""
    current, last = season_key(), get_kv('quiz_season')
    if last == current:
        return
    set_kv('quiz_season', current)
    if last:
        threading.Thread(target=announce_season, args=(last,), daemon=True).start()


def quiz_scheduler():
    time.sleep(90)
    try:
        load_pool()                                             # прогрев: первый вопрос не будет ждать загрузки чартов
    except Exception as e:
        print(f"[ВИКТОРИНА ПРОГРЕВ] {e}")
    while True:
        try:
            check_season_rollover()
            quiz_tick()
        except Exception as e:
            print(f"[ВИКТОРИНА] {e}")
            report_error("Планировщик викторины", e)
        time.sleep(60)
