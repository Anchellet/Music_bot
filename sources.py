"""Поиск и скачивание музыки: YouTube, YouTube Music, SoundCloud, ссылки."""
import os
import difflib
import re
import time
import threading
from urllib.parse import quote
from urllib.parse import urlparse

import requests
import yt_dlp
from concurrent.futures import ThreadPoolExecutor

from config import DATA_DIR, DownloadCancelled, MAX_DURATION_SEC, PLAYLIST_FETCH_MAX, SEARCH_TTL_SEC, UserError, search_ttl_cache
from texts import DEFAULT_LANG, tl


COOKIES_FILE = os.path.join(DATA_DIR, 'cookies.txt')   # в DATA_DIR переживает передеплой
yt_blocked_until = 0.0
_search_locks_guard = threading.Lock()
_search_locks = {}


def _lock_for_search(key):
    with _search_locks_guard:
        lock = _search_locks.get(key)
        if lock is None:
            lock = threading.Lock()
            _search_locks[key] = lock
        if len(_search_locks) > 256:
            for old_key in list(_search_locks)[:128]:
                if old_key != key and not _search_locks[old_key].locked():
                    _search_locks.pop(old_key, None)
        return lock


def ydl_base():
    opts = {'quiet': True, 'no_warnings': True, 'noplaylist': True, 'socket_timeout': 20}
    for path in (COOKIES_FILE, 'cookies.txt'):  # необязательно: куки YouTube (загружаются командой /cookies)
        if os.path.exists(path):
            opts['cookiefile'] = path
            break
    return opts


def save_cookies(data):
    """Сохраняет новые куки YouTube и сразу снимает паузу после блокировки."""
    global yt_blocked_until
    with open(COOKIES_FILE, 'wb') as f:
        f.write(data)
    yt_blocked_until = 0.0
    search_ttl_cache.clear()


def yt_is_blocked():
    """YouTube временно не отдаёт треки -> идём в SoundCloud."""
    return time.time() < yt_blocked_until


def mark_yt_blocked(error):
    """Pause YouTube requests after an explicit anti-bot or rate-limit response."""
    global yt_blocked_until
    text = str(error).casefold()
    blocked_signals = (
        "sign in", "confirm you", "confirm you're not a bot", "http error 429", "too many requests",
    )
    if any(signal in text for signal in blocked_signals):
        was_blocked = yt_is_blocked()
        yt_blocked_until = time.time() + 600
        if not was_blocked:
            print("[YOUTUBE] rate limited or sign-in required; pausing YouTube requests for 10 minutes")

def check_youtube():
    """Живая проверка YouTube: поиск и получение данных видео. Возвращает словарь с итогами.
    Если не работает ни то ни другое, YouTube на 10 минут исключается, и поиск идёт через SoundCloud и Deezer."""
    global yt_blocked_until
    started = time.time()
    result = {'version': getattr(getattr(yt_dlp, 'version', None), '__version__', '?'), 'search': False, 'degraded': False,
             'extract': False, 'search_note': '', 'extract_note': ''}
    try:
        opts = {**ydl_base(), 'extract_flat': True, 'socket_timeout': 15}
        with yt_dlp.YoutubeDL(opts) as ydl:
            found = ydl.extract_info("ytsearch3:rick astley never gonna give you up", download=False)
        items = [item for item in (found or {}).get('entries') or [] if item]
        titled = [item for item in items if item.get('title')]
        result['search'] = bool(titled)
        result['degraded'] = bool(items) and len(titled) < len(items)
        result['search_note'] = f"{len(titled)} из {len(items)} с названием"
    except Exception as e:
        result['search_note'] = str(e)[:150]
        mark_yt_blocked(e)
    try:
        with yt_dlp.YoutubeDL({**ydl_base(), 'socket_timeout': 20}) as ydl:
            info = ydl.extract_info("https://www.youtube.com/watch?v=dQw4w9WgXcQ", download=False)
        formats = (info or {}).get('formats') or []
        result['extract'] = bool(formats)
        result['extract_note'] = f"{len(formats)} форматов"
    except Exception as e:
        result['extract_note'] = str(e)[:150]
        mark_yt_blocked(e)
    if not result['search'] and not result['extract']:
        yt_blocked_until = max(yt_blocked_until, time.time() + 600)
    result['seconds'] = round(time.time() - started, 1)
    return result


YT_THUMB = "https://i.ytimg.com/vi/{}/hqdefault.jpg"


def _fill_missing(entries):
    """Иногда YouTube отдаёт плоскому поиску пустые название и автора: добираем их через oEmbed (он работает без yt-dlp)."""
    gaps = [e for e in entries if e.get('source') == 'yt' and (e['title'] == 'Unknown' or e['uploader'] == 'Unknown')]
    if not gaps:
        return

    def fill(entry):
        title = author = None
        try:
            title, author = youtube_oembed(entry['url'])
        except Exception as e:
            print(f"[OEMBED] {e}")
        if not title and entry['title'] == 'Unknown' and not yt_is_blocked():
            try:                    # oEmbed не помог: берём данные самого видео
                with yt_dlp.YoutubeDL({**ydl_base(), 'socket_timeout': 10}) as ydl:
                    info = ydl.extract_info(entry['url'], download=False, process=False) or {}
                title, author = info.get('title'), info.get('uploader') or info.get('channel')
                entry['duration'] = entry['duration'] or info.get('duration')
            except Exception as e:
                print(f"[YT INFO] {e}")
                mark_yt_blocked(e)
        if title and entry['title'] == 'Unknown':
            entry['title'] = title
        if author and entry['uploader'] == 'Unknown':
            entry['uploader'] = author

    with ThreadPoolExecutor(max_workers=5) as executor:
        list(executor.map(fill, gaps))


def normalize_entry(raw, source):
    video_id = raw.get('id')
    if not video_id:
        return None
    if source == 'yt' and not re.fullmatch(r'[\w-]{11}', str(video_id)):
        return None      # каналы и плейлисты из выдачи YouTube Music: это не треки
    if raw.get('is_live') or raw.get('live_status') in ('is_live', 'is_upcoming'):
        return None
    url = raw.get('url') or raw.get('webpage_url') or ''
    if source == 'yt' and not url.startswith('http'):
        url = f"https://www.youtube.com/watch?v={video_id}"
    if not url.startswith('http'):
        return None
    if source == 'yt':
        thumb = YT_THUMB.format(video_id)
    else:
        thumbs = raw.get('thumbnails') or []
        thumb = raw.get('thumbnail') or (thumbs[-1].get('url') if thumbs else None)
    return {
        'key': f"{source}:{video_id}",
        'source': source,
        'url': url,
        'title': raw.get('title') or 'Unknown',
        'uploader': raw.get('uploader') or raw.get('channel') or 'Unknown',
        'duration': raw.get('duration'),
        'thumb': thumb,
    }


def flat_search(source, query, limit=5):
    """Источники: yt (YouTube), ytm (YouTube Music, там чаще точные студийные версии), sc (SoundCloud)."""
    opts = {**ydl_base(), 'extract_flat': True, 'socket_timeout': 12}
    if source == 'ytm':
        target = "https://music.youtube.com/search?q=" + quote(query)
        opts['playlistend'] = limit + 1
    else:
        target = f"{'ytsearch' if source == 'yt' else 'scsearch'}{limit + 1}:{query}"
    with yt_dlp.YoutubeDL(opts) as ydl:
        result = ydl.extract_info(target, download=False)
    source = 'yt' if source == 'ytm' else source
    entries = []
    for raw in (result or {}).get('entries') or []:
        entry = normalize_entry(raw, source) if raw else None
        if entry and (not entry['duration'] or entry['duration'] <= MAX_DURATION_SEC):
            entries.append(entry)
    _fill_missing(entries)
    entries = [e for e in entries if e['title'] != 'Unknown']      # без названия трек не покажешь: лучше перейти к следующему источнику
    return entries[:limit]


def _deezer_search(query):
    response = requests.get("https://api.deezer.com/search", params={"q": query, "limit": 5}, timeout=7)
    response.raise_for_status()
    tracks = (response.json() or {}).get("data") or []
    entries = []
    for track in tracks:
        artist = (track.get("artist") or {}).get("name")
        title = track.get("title")
        if not title or not artist:
            continue
        entries.append({"key": f"deezer:{track.get('id')}", "source": "deezer",
                        "url": track.get("link") or "", "title": title, "uploader": artist,
                        "duration": track.get("duration"), "thumb": (track.get("album") or {}).get("cover_medium")})
    return entries


def _similarity(query, entry):
    wanted = " ".join(re.findall(r"\w+", query.casefold()))
    candidate = " ".join(re.findall(r"\w+", f"{entry.get('uploader', '')} {entry.get('title', '')}".casefold()))
    return difflib.SequenceMatcher(None, wanted, candidate).ratio()


def search_tracks(query, limit=5):
    """Use cached provider searches and coalesce concurrent duplicate queries."""
    normalized = " ".join(query.casefold().split())
    key = f"{limit}:{normalized}"
    lock = _lock_for_search(key)
    with lock:
        now = time.time()
        cached = search_ttl_cache.get(key)
        if cached and now - cached[0] < SEARCH_TTL_SEC:
            return list(cached[1])

        order = ('sc', 'deezer', 'yt') if yt_is_blocked() else ('yt', 'ytm', 'sc', 'deezer')
        entries = []
        errors = []
        seen = set()
        for source in order:
            if source == 'deezer' and entries:      # Deezer только если больше нигде ничего нет
                break
            try:
                found = _deezer_search(query) if source == 'deezer' else flat_search(source, query, limit)
                for item in found:
                    if item['key'] not in seen:
                        seen.add(item['key'])
                        if source == 'deezer':
                            item['suggested'] = True
                        entries.append(item)
            except Exception as e:
                print(f"[SEARCH {source}] {e}")
                errors.append(f"{source}: {e}")
                if source in ('yt', 'ytm'):
                    mark_yt_blocked(e)
            if len(entries) >= 5:               # мало результатов: добираем из следующего источника
                break
        entries = entries[:limit]
        if len(search_ttl_cache) > 200:
            search_ttl_cache.clear()
        # If providers found nothing, offer likely typo corrections from the metadata catalog.
        if not entries:
            try:
                suggestions = _deezer_search(query)
                entries = [item for item in suggestions if _similarity(query, item) >= 0.42][:5]
                for item in entries:
                    item['suggested'] = True
            except Exception:
                pass
        # Briefly cache empty results too, preventing repeated bursts for unavailable queries.
        # But a total failure of all sources is a temporary fault: raise it without caching.
        if not entries and len(errors) == len(order):
            raise RuntimeError("All search sources failed: " + " | ".join(errors)[:300])
        search_ttl_cache[key] = (time.time(), entries)
        return list(entries)


class SourceUnavailableError(RuntimeError):
    """No provider could supply a complete audio file for this track."""


def download_audio(entry, work_dir, performer, title, hook, cancel_event=None):
    """Try the selected link, then matching SoundCloud and available YouTube candidates."""
    outtmpl = os.path.join(work_dir, 'audio.%(ext)s')
    mp3_path = os.path.join(work_dir, 'audio.mp3')
    expected = entry.get('duration')
    base_opts = {
        **ydl_base(),
        'format': 'bestaudio[abr<=160]/bestaudio/best',
        'postprocessors': [{'key': 'FFmpegExtractAudio', 'preferredcodec': 'mp3', 'preferredquality': '128'}],
        'outtmpl': outtmpl,
        'noprogress': True,
        'progress_hooks': [hook],
        'concurrent_fragment_downloads': 4,
        'http_chunk_size': 10 * 1024 * 1024,
        'retries': 2,
        'fragment_retries': 2,
        'max_filesize': 80 * 1024 * 1024,
        'match_filter': yt_dlp.utils.match_filter_func(f"duration <=? {MAX_DURATION_SEC}"),
    }

    def try_target(source, target):
        # Do not let a failed or partial previous attempt become the next result.
        for name in os.listdir(work_dir):
            if name.startswith('audio'):
                audio_path = os.path.join(work_dir, name)
                if os.path.isfile(audio_path):
                    try:
                        os.remove(audio_path)
                    except OSError:
                        pass
        if cancel_event is not None and cancel_event.is_set():
            raise DownloadCancelled()
        opts = dict(base_opts)
        if source != 'yt':
            opts.pop('cookiefile', None)
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(target, download=True)
        if info and info.get('entries'):
            info = next((item for item in info['entries'] if item), None)
        if not info or not os.path.exists(mp3_path):
            raise RuntimeError('provider returned no audio file')
        duration = info.get('duration')
        if expected and duration and duration < expected * 0.5:
            raise RuntimeError('provider returned only a short preview')
        return info, mp3_path

    last_error = None
    direct_targets = []
    if entry['source'] == 'yt' and not yt_is_blocked():
        direct_targets.append(('yt', entry['url']))
    elif entry['source'] in ('sc', 'bandcamp'):
        direct_targets.append((entry['source'], entry['url']))

    for source, target in direct_targets:
        try:
            return try_target(source, target)
        except DownloadCancelled:
            raise
        except Exception as exc:
            last_error = exc
            print(f"[SOURCE {source}] direct download failed: {exc}")
            if source == 'yt':
                mark_yt_blocked(exc)

    # Search several candidates instead of trusting a single possibly unrelated result.
    try:
        soundcloud_candidates = flat_search('sc', f"{performer} {title}")
    except Exception as exc:
        soundcloud_candidates = []
        last_error = exc
        print(f"[SOURCE sc] fallback search failed: {exc}")

    query = f"{performer} {title}"
    scored = []
    for candidate in soundcloud_candidates:
        if candidate.get('url') == entry.get('url'):
            continue
        duration = candidate.get('duration')
        if expected and duration and duration < expected * 0.5:
            continue
        score = _similarity(query, candidate)
        if score >= 0.30:
            scored.append((score, candidate))
    scored.sort(key=lambda item: item[0], reverse=True)
    for _, candidate in scored[:3]:
        try:
            return try_target('sc', candidate['url'])
        except DownloadCancelled:
            raise
        except Exception as exc:
            last_error = exc
            print(f"[SOURCE sc] candidate failed: {exc}")

    # YouTube may recover later, but do not query it during its cooldown.
    if not yt_is_blocked():
        try:
            youtube_candidates = flat_search('yt', f"{performer} {title} audio")
        except Exception as exc:
            youtube_candidates = []
            last_error = exc
            mark_yt_blocked(exc)
            print(f"[SOURCE yt] fallback search failed: {exc}")
        for candidate in youtube_candidates[:2]:
            duration = candidate.get('duration')
            if expected and duration and duration < expected * 0.5:
                continue
            try:
                return try_target('yt', candidate['url'])
            except DownloadCancelled:
                raise
            except Exception as exc:
                last_error = exc
                print(f"[SOURCE yt] candidate failed: {exc}")
                mark_yt_blocked(exc)
                if yt_is_blocked():
                    break

    expected_failures = {'provider returned no audio file', 'provider returned only a short preview'}
    if isinstance(last_error, (OSError, TypeError, KeyError, ValueError)):
        raise last_error
    if isinstance(last_error, RuntimeError) and str(last_error) not in expected_failures:
        raise last_error

    detail = str(last_error)[:180] if last_error else 'no matching full-length result'
    raise SourceUnavailableError(f"No complete audio candidate found in available sources ({detail}).")

LINK_RE = re.compile(r'https?://\S+')


YT_HOSTS = ('youtube.com', 'm.youtube.com', 'music.youtube.com', 'youtu.be')


SC_HOSTS = ('soundcloud.com', 'm.soundcloud.com', 'on.soundcloud.com')
BANDCAMP_HOSTS = ('bandcamp.com',)


def youtube_oembed(url):
    """Название и автор без yt-dlp: работает, даже когда YouTube блокирует хостинг."""
    r = requests.get("https://www.youtube.com/oembed", params={'url': url, 'format': 'json'}, timeout=8)
    if r.ok:
        data = r.json()
        return data.get('title'), data.get('author_name')
    return None, None


def entry_from_link(url, lang=DEFAULT_LANG):
    host = (urlparse(url).hostname or '').lower()
    if host.startswith('www.'):
        host = host[4:]
    is_yt = host in YT_HOSTS
    is_sc = host in SC_HOSTS
    is_bandcamp = host in BANDCAMP_HOSTS or host.endswith('.bandcamp.com')
    if not (is_yt or is_sc or is_bandcamp):
        raise UserError(tl(lang, 'link_bad'))
    source = 'yt' if is_yt else ('sc' if is_sc else 'bandcamp')

    try:
        with yt_dlp.YoutubeDL({**ydl_base(), 'socket_timeout': 12}) as ydl:
            info = ydl.extract_info(url, download=False)
        if info and info.get('entries'):
            info = next((item for item in info['entries'] if item), None)
        if info:
            entry = normalize_entry({**info, 'url': info.get('webpage_url') or url}, source)
            if entry:
                return entry
            raise UserError(tl(lang, 'link_live'))
    except UserError:
        raise
    except Exception as e:
        print(f"[ССЫЛКА] {e}")
        mark_yt_blocked(e)

    if is_yt:  # запасной путь: достаём название через oEmbed
        match = re.search(r'(?:v=|youtu\.be/|shorts/|embed/)([\w-]{11})', url)
        title, author = youtube_oembed(url)
        if match and title:
            return {'key': f"yt:{match.group(1)}", 'source': 'yt', 'url': url, 'title': title,
                    'uploader': author or 'Unknown', 'duration': None, 'thumb': YT_THUMB.format(match.group(1))}
    raise UserError(tl(lang, 'link_unreadable'))


def is_playlist_url(url):
    """Ссылка именно на плейлист (а не на одно видео из плейлиста)."""
    parsed = urlparse(url)
    host = (parsed.hostname or '').lower().removeprefix('www.')
    if host in YT_HOSTS:
        return parsed.path.rstrip('/') == '/playlist' and 'list=' in (parsed.query or '')
    if host in SC_HOSTS:
        return '/sets/' in parsed.path
    return False


def playlist_from_link(url, lang=DEFAULT_LANG, limit=PLAYLIST_FETCH_MAX):
    """(название, список записей, всего в плейлисте). Удалённые и закрытые видео пропускаем."""
    host = (urlparse(url).hostname or '').lower().removeprefix('www.')
    source = 'yt' if host in YT_HOSTS else 'sc'
    try:
        opts = {**ydl_base(), 'noplaylist': False, 'extract_flat': 'in_playlist', 'playlistend': limit, 'socket_timeout': 20}
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as e:
        print(f"[ПЛЕЙЛИСТ] {e}")
        mark_yt_blocked(e)
        raise UserError(tl(lang, 'link_unreadable'))
    entries = []
    for raw in (info or {}).get('entries') or []:
        entry = normalize_entry(raw, source) if raw else None
        if entry and entry['title'] not in ('[Private video]', '[Deleted video]'):
            entries.append(entry)
    total = (info or {}).get('playlist_count') or len(entries)
    return ((info or {}).get('title') or 'Playlist'), entries, max(total, len(entries))
