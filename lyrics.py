"""Поиск текстов песен (LRCLIB, lyrics.ovh)."""
import re
import time

import requests

from errors import report_error
from helpers import _clean_for_lyrics, _norm
from texts import DEFAULT_LANG, tl


CYR_RE = re.compile(r'[а-яёіїєґ]', re.IGNORECASE)


LRC_TIME_RE = re.compile(r'\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]')


LYRICS_HEADERS = {'User-Agent': 'MusicTelegramBot/1.0'}   # только латиница: HTTP-заголовки не принимают кириллицу


LYRICS_MIN_SCORE = 0.65          # ниже этого считаем, что нашлась другая песня


LYRICS_BUDGET_SEC = 25           # общий лимит времени на поиск текста


def _cyr_share(text):
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for c in letters if CYR_RE.match(c)) / len(letters)


def _match_score(item_artist, item_title, artist, title):
    """0..1: насколько найденная песня совпадает с нужной (название важнее автора)."""
    want_t, got_t = set(_norm(title).split()), set(_norm(item_title).split())
    want_a, got_a = set(_norm(artist).split()), set(_norm(item_artist).split())
    if not want_t or not got_t:
        return 0.0
    title_score = len(want_t & got_t) / len(want_t | got_t)
    artist_score = len(want_a & got_a) / len(want_a) if want_a else 0.5
    if want_a and artist_score == 0 and len(want_t) < 2:
        return 0.0   # короткое название и другой автор: почти наверняка чужая песня
    return title_score * 0.65 + artist_score * 0.35


def _item_text(item):
    text = (item.get('plainLyrics') or '').strip()
    if not text and item.get('syncedLyrics'):
        text = LRC_TIME_RE.sub('', item['syncedLyrics'])
        text = '\n'.join(line.strip() for line in text.splitlines()).strip()
    return text


def _lyrics_lrclib(artist, title):
    """LRCLIB: несколько запросов, выбор лучшего совпадения, у русских песен приоритет русскому тексту."""
    want_cyr = bool(CYR_RE.search(f"{artist} {title}"))
    queries = [
        {'track_name': title, 'artist_name': artist},
        {'q': f"{artist} {title}"},
        {'q': title},
    ]
    started = time.time()
    best, best_score = None, 0.0
    errors = 0
    seen = set()
    for params in queries:
        if time.time() - started > LYRICS_BUDGET_SEC / 2:
            break
        try:
            r = requests.get("https://lrclib.net/api/search", params=params, headers=LYRICS_HEADERS, timeout=8)
            r.raise_for_status()
            items = r.json() or []
        except Exception as e:
            errors += 1
            print(f"[ТЕКСТ lrclib] {params}: {e}")
            continue
        for item in items:
            if item.get('id') in seen or item.get('instrumental'):
                continue
            seen.add(item.get('id'))
            text = _item_text(item)
            if not text:
                continue
            score = _match_score(item.get('artistName'), item.get('trackName') or item.get('name'), artist, title)
            if want_cyr:
                share = _cyr_share(text)
                score += 0.15 if share > 0.5 else (-0.1 if share < 0.1 else 0)   # русский текст в приоритете
            if score > best_score:
                best, best_score = text, score
        if best_score >= 1.0:
            break
    if best and best_score >= LYRICS_MIN_SCORE:
        return best
    if errors == len(queries):
        raise RuntimeError("lrclib не отвечает")
    return None


def _lyrics_ovh(artist, title):
    """Запасной источник: lyrics.ovh (по-русски покрывает хуже, поэтому он второй)."""
    r = requests.get("https://api.lyrics.ovh/v1/" + requests.utils.quote(artist.strip(), safe='') + "/" +
                     requests.utils.quote(title.strip(), safe=''), headers=LYRICS_HEADERS, timeout=8)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return (r.json().get('lyrics') or '').strip() or None


def _trim_lyrics(text, lang=DEFAULT_LANG, limit=3000):
    if len(text) <= limit:
        return text
    cut = text[:limit]
    if '\n' in cut:
        cut = cut[:cut.rfind('\n')]
    return cut + "…\n\n" + tl(lang, 'lyr_trimmed')


def get_lyrics(artist, title, lang=DEFAULT_LANG):
    """Возвращает (текст, None) или (None, сообщение об ошибке)."""
    clean_artist, clean_title = _clean_for_lyrics(artist), _clean_for_lyrics(title)
    first_artist = re.split(r',|&|\sи\s|\sx\s|\sfeat\.?\s|\sft\.?\s', clean_artist, flags=re.IGNORECASE)[0].strip()
    variants = [(clean_artist, clean_title)]
    if first_artist and first_artist != clean_artist:
        variants.append((first_artist, clean_title))   # у дуэтов ищем ещё и по первому автору

    answered = False
    started = time.time()
    for source in (_lyrics_lrclib, _lyrics_ovh):
        for art, name in variants:
            if time.time() - started > LYRICS_BUDGET_SEC:
                break
            try:
                text = source(art, name)
                answered = True
                if text:
                    return _trim_lyrics(text, lang), None
            except Exception as e:
                print(f"[ОШИБКА ТЕКСТА] {source.__name__}: {e}")
    if answered:
        return None, 'lyr_none'
    report_error("Тексты песен", RuntimeError("Ни один сервис текстов не ответил"), f"🎵 {artist} — {title}")
    return None, 'lyr_down'
