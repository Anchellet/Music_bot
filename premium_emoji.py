"""Премиум (кастомные) эмодзи в сообщениях и на кнопках.

Как это работает:
  1. Админ добавляет наборы эмодзи командой /emojipack ссылка. Бот читает набор и запоминает,
     какое обычное эмодзи (🎵) заменять каким премиум-эмодзи. Соответствие хранится в базе (попадает в бэкапы).
  2. Все исходящие сообщения бота пропускаются через замену: тексты в коде менять не нужно.
  3. Если Telegram отклоняет сообщение из-за эмодзи, бот отправляет его обычным и после трёх сбоев
     подряд сам выключает премиум-эмодзи и пишет админу.
Условие Telegram: у аккаунта-владельца бота должен быть Telegram Premium.
"""
import copy
import glob
import html
import json
import math
import os
import re
import time
from collections import Counter

from telebot import types

from config import ADMIN_ID, PREMIUM_EMOJI, PREMIUM_EMOJI_BUTTONS, bot
from database import db, get_kv, set_kv
from helpers import h

VS16, KEYCAP, ZWJ = "\ufe0f", "\u20e3", "\u200d"
_state = {'map': {}, 'regex': None, 'start_regex': None, 'on': True, 'failures': [], 'buttons_ok': None}
_orig = {}

# Что считаем эмодзи. Только настоящие эмодзи: обычные цифры, буквы, #, стрелки ← → сюда не попадают,
# иначе бот начнёт заменять их в любом тексте и Telegram отклонит сообщения (ENTITY_TEXT_INVALID).
_EMOJI_BASE = ("[\U0001F300-\U0001FAFF\u00a9\u00ae\u203c\u2049\u2122\u2139\u2194-\u2199\u21a9\u21aa\u231a\u231b\u2328\u23cf"
               "\u23e9-\u23f3\u23f8-\u23fa\u24c2\u25aa\u25ab\u25b6\u25c0\u25fb-\u25fe\u2600-\u27bf\u2934\u2935"
               "\u2b05-\u2b07\u2b1b\u2b1c\u2b50\u2b55\u3030\u303d\u3297\u3299]")
CLUSTER_RE = re.compile(r"[0-9#*]\ufe0f?\u20e3"                                    # цифра в рамке: 5️⃣
                        r"|[\U0001F1E6-\U0001F1FF]{2}"                              # флаг
                        r"|" + _EMOJI_BASE + r"\ufe0f?[\U0001F3FB-\U0001F3FF]?"
                        r"(?:\u200d" + _EMOJI_BASE + r"\ufe0f?[\U0001F3FB-\U0001F3FF]?)*")
# символы из BMP, у которых эмодзи-вид включается только селектором VS16 (❤️, ✏️, ⚙️). Остальные отображаются как эмодзи сами.
DEFAULT_BMP = {chr(code) for code in (
    0x231A, 0x231B, 0x23E9, 0x23EA, 0x23EB, 0x23EC, 0x23F0, 0x23F3,
    0x25FD, 0x25FE, 0x2614, 0x2615, 0x2648, 0x2649, 0x264A, 0x264B,
    0x264C, 0x264D, 0x264E, 0x264F, 0x2650, 0x2651, 0x2652, 0x2653,
    0x267F, 0x2693, 0x26A1, 0x26AA, 0x26AB, 0x26BD, 0x26BE, 0x26C4,
    0x26C5, 0x26CE, 0x26D4, 0x26EA, 0x26F2, 0x26F3, 0x26F5, 0x26FA,
    0x26FD, 0x2705, 0x270A, 0x270B, 0x2728, 0x274C, 0x274E, 0x2753,
    0x2754, 0x2755, 0x2757, 0x2795, 0x2796, 0x2797, 0x27B0, 0x27BF,
    0x2B1B, 0x2B1C, 0x2B50, 0x2B55)}


def canon_key(cluster):
    """Единый вид ключа: у символов, которым нужен VS16, он добавляется, у остальных убирается."""
    if KEYCAP in cluster:
        return cluster.replace(VS16, "")
    base = cluster.replace(VS16, "")
    if ZWJ in cluster:
        return cluster
    if len(base) == 1 and ord(base) < 0x10000 and base not in DEFAULT_BMP:
        return base + VS16
    return base


def emoji_key(raw):
    """Первое эмодзи из строки в каноническом виде или None, если там не эмодзи (цифра, буква, стрелка…)."""
    match = CLUSTER_RE.match(raw or "")
    return canon_key(match.group(0)) if match else None


def key_pattern(key):
    """Как искать ключ в тексте. Символ, которому нужен VS16, без него не трогаем (это может быть обычный текст)."""
    if KEYCAP in key:
        return re.escape(key[0]) + VS16 + "?" + KEYCAP
    if key.endswith(VS16) or ZWJ in key or len(key) > 2:
        return re.escape(key)
    return re.escape(key) + VS16 + "?"


def _drop_bad_rows():
    """Чистит базу от мусорных ключей прошлых версий (цифры, буквы…) и приводит старые ключи к каноническому виду."""
    for table, extra in (("emoji_map", "custom_id, pack"), ("emoji_alts", "custom_id, pack, ord")):
        for row in db(f"SELECT emoji, {extra} FROM {table}", fetch="all"):
            raw = row[0]
            key = emoji_key(raw)
            if key == raw:
                continue
            db(f"DELETE FROM {table} WHERE emoji = ?" + (" AND custom_id = ?" if table == "emoji_alts" else ""),
               (raw, row[1]) if table == "emoji_alts" else (raw,))
            if key:
                if table == "emoji_map":
                    db("INSERT OR IGNORE INTO emoji_map (emoji, custom_id, pack) VALUES (?, ?, ?)", (key, row[1], row[2]))
                else:
                    db("INSERT OR IGNORE INTO emoji_alts (emoji, custom_id, pack, ord) VALUES (?, ?, ?, ?)", (key, row[1], row[2], row[3]))


def load_map():
    _drop_bad_rows()
    rows = db("SELECT emoji, custom_id FROM emoji_map", fetch="all")
    _state['map'] = {emoji: str(cid) for emoji, cid in rows}
    keys = sorted(_state['map'], key=len, reverse=True)
    if keys:
        pattern = re.compile("(?:" + "|".join(key_pattern(k) for k in keys) + ")")
        _state['regex'] = _state['start_regex'] = pattern
    else:
        _state['regex'] = _state['start_regex'] = None


def save_emoji(emoji, custom_id, pack="", replace=True):
    """Запоминает пару. Возвращает False, если это не эмодзи (такие метки в картах не нужны)."""
    key = emoji_key(emoji)
    if not key:
        return False
    sql = "INSERT OR REPLACE" if replace else "INSERT OR IGNORE"
    db(f"{sql} INTO emoji_map (emoji, custom_id, pack) VALUES (?, ?, ?)", (key, str(custom_id), pack))
    return True


def is_active():
    return bool(PREMIUM_EMOJI and _state['on'] and _state['map'])


def set_enabled(value):
    _state['on'] = bool(value)
    _state['failures'].clear()
    set_kv('premium_emoji', '1' if value else '0')


def used_emojis():
    """Какие эмодзи использует код бота (только те, что бот реально сможет заменить)."""
    found = set()
    folder = os.path.dirname(os.path.abspath(__file__))
    for path in glob.glob(os.path.join(folder, "*.py")):
        try:
            with open(path, encoding="utf-8") as f:
                content = f.read()
        except OSError:
            continue
        for match in CLUSTER_RE.finditer(content):
            key = canon_key(match.group(0))
            if re.fullmatch(key_pattern(key), match.group(0)):
                found.add(key)
    return sorted(found)


# =====================================================================
#  ЗАМЕНА В ТЕКСТЕ
# =====================================================================
_TAG_RE = re.compile(r"(<[^>]*>)")
_TAG_NAME_RE = re.compile(r"</?\s*([a-zA-Z-]+)")


def has_mapped(text):
    return bool(_state['regex'] and _state['regex'].search(text))


def premiumize(text, limit=90):
    """Оборачивает известные эмодзи в <tg-emoji>. Работает с HTML-текстом: теги, <code>, <pre>
    и уже заменённые эмодзи не трогает, поэтому повторный вызов безопасен."""
    regex = _state['regex']
    if not regex or not text:
        return text
    out, depth, count = [], 0, [0]
    mapping = _state['map']

    def sub(match):
        if count[0] >= limit:                      # у Telegram есть предел на число сущностей в сообщении
            return match.group(0)
        emoji_id = mapping.get(canon_key(match.group(0)))
        if not emoji_id:
            return match.group(0)
        count[0] += 1
        return f'<tg-emoji emoji-id="{emoji_id}">{match.group(0)}</tg-emoji>'

    for part in _TAG_RE.split(text):
        if part.startswith("<") and part.endswith(">"):
            found = _TAG_NAME_RE.match(part)
            tag = found.group(1).lower() if found else ""
            if tag in ("code", "pre", "tg-emoji"):
                if part.startswith("</"):
                    depth = max(0, depth - 1)
                elif not part.endswith("/>"):
                    depth += 1
            out.append(part)
        elif depth or not part:
            out.append(part)
        else:
            out.append(regex.sub(sub, part))
    return "".join(out)


# =====================================================================
#  ИКОНКИ НА КНОПКАХ (не зависят от версии библиотеки telebot)
# =====================================================================
class IconButton(types.InlineKeyboardButton):
    """Inline-кнопка с полем icon_custom_emoji_id (Bot API 9.4)."""
    icon_custom_emoji_id = None

    def to_dict(self):
        data = super().to_dict()
        if self.icon_custom_emoji_id:
            data['icon_custom_emoji_id'] = str(self.icon_custom_emoji_id)
        return data


def buttons_supported():
    """Проверяем один раз, что наша кнопка действительно попадает в JSON, который уходит в Telegram."""
    if _state['buttons_ok'] is None:
        try:
            btn = IconButton("x", callback_data="a")
            btn.icon_custom_emoji_id = "1"
            markup = types.InlineKeyboardMarkup()
            markup.add(btn)
            _state['buttons_ok'] = "icon_custom_emoji_id" in json.dumps(markup.to_dict() if hasattr(markup, 'to_dict') else json.loads(markup.to_json()))
        except Exception as e:
            print(f"[ПРЕМИУМ-ЭМОДЗИ] иконки на кнопках недоступны: {e}")
            _state['buttons_ok'] = False
    return _state['buttons_ok']


def convert_reply_markup(markup):
    """То же для кнопок обычной клавиатуры (главное меню): эмодзи в начале подписи становится иконкой кнопки.
    Когда человек нажимает такую кнопку, Telegram присылает подпись уже без эмодзи: это учтено в MENU_LOOKUP."""
    if not (PREMIUM_EMOJI_BUTTONS and _state['start_regex']):
        return markup
    changed, rows = False, []
    for row in markup.keyboard:
        new_row = []
        for button in row:
            text = (button.get('text') if isinstance(button, dict) else None) or ''
            match = _state['start_regex'].match(text)
            rest = text[match.end():].lstrip() if match else ''
            emoji_id = _state['map'].get(canon_key(match.group(0))) if match else None
            if emoji_id and rest:
                new_row.append(dict(button, text=rest, icon_custom_emoji_id=str(emoji_id)))
                changed = True
            else:
                new_row.append(button)
        rows.append(new_row)
    if not changed:
        return markup
    new_markup = copy.copy(markup)
    new_markup.keyboard = rows
    return new_markup


def convert_markup(markup):
    """Копия клавиатуры, где эмодзи в начале текста кнопки заменено иконкой. Исходную не меняем."""
    if isinstance(markup, types.ReplyKeyboardMarkup):
        return convert_reply_markup(markup)
    if not (PREMIUM_EMOJI_BUTTONS and _state['start_regex'] and buttons_supported()):
        return markup
    changed, rows = False, []
    for row in markup.keyboard:
        new_row = []
        for button in row:
            text = getattr(button, 'text', '') or ''
            match = _state['start_regex'].match(text)
            rest = text[match.end():].lstrip() if match else ''
            emoji_id = _state['map'].get(canon_key(match.group(0))) if match else None
            if emoji_id and rest:                   # кнопка только из эмодзи (❌, ◀️) остаётся как есть
                new_button = copy.copy(button)
                new_button.__class__ = IconButton
                new_button.text = rest
                new_button.icon_custom_emoji_id = emoji_id
                new_row.append(new_button)
                changed = True
            else:
                new_row.append(button)
        rows.append(new_row)
    if not changed:
        return markup
    new_markup = copy.copy(markup)
    new_markup.keyboard = rows
    return new_markup


# =====================================================================
#  ПЕРЕХВАТ ИСХОДЯЩИХ СООБЩЕНИЙ
# =====================================================================
# метод -> (позиция текста среди позиционных аргументов, имя параметра с текстом,
#           позиция reply_markup, позиция parse_mode среди позиционных аргументов)
METHODS = {
    'send_message': (1, 'text', None, 2),
    'reply_to': (1, 'text', None, None),
    'edit_message_text': (0, 'text', None, 4),
    'send_photo': (None, 'caption', None, None),
    'send_voice': (None, 'caption', None, None),
    'send_audio': (None, 'caption', None, None),
    'send_document': (None, 'caption', None, None),
    'send_video': (None, 'caption', None, None),
    'edit_message_caption': (0, 'caption', None, 4),
    'edit_message_reply_markup': (None, None, 3, None),
}


def _transform(args, kwargs, spec):
    """Возвращает (args, kwargs) с премиум-эмодзи или None, если менять нечего."""
    pos, text_key, markup_pos, mode_pos = spec
    new_args, new_kwargs, changed = list(args), dict(kwargs), False

    if text_key:
        in_args = False
        text = kwargs.get(text_key)
        if text is None and pos is not None and len(args) > pos:
            text, in_args = args[pos], True
        positional_mode = mode_pos is not None and len(args) > mode_pos   # parse_mode передан позиционно: не трогаем
        has_entities = kwargs.get('entities') or kwargs.get('caption_entities')
        if isinstance(text, str) and text and not has_entities and not positional_mode:
            mode = kwargs.get('parse_mode')
            new_text = text
            if mode is None and has_mapped(text):
                new_text = premiumize(html.escape(text, quote=False))
                new_kwargs['parse_mode'] = 'HTML'
            elif mode and str(mode).upper() == 'HTML':
                new_text = premiumize(text)
            if new_text != text:
                changed = True
                if in_args:
                    new_args[pos] = new_text
                else:
                    new_kwargs[text_key] = new_text

    markup, in_args = kwargs.get('reply_markup'), False
    if markup is None and markup_pos is not None and len(args) > markup_pos:
        markup, in_args = args[markup_pos], True
    if isinstance(markup, (types.InlineKeyboardMarkup, types.ReplyKeyboardMarkup)):
        new_markup = convert_markup(markup)
        if new_markup is not markup:
            changed = True
            if in_args:
                new_args[markup_pos] = new_markup
            else:
                new_kwargs['reply_markup'] = new_markup
    return (tuple(new_args), new_kwargs) if changed else None


def _looks_like_emoji_error(error):
    text = str(error).lower()
    return any(word in text for word in ("emoji", "entities", "entity", "document_invalid", "icon_"))


def _note_failure(error):
    now = time.time()
    failures = _state['failures']
    failures.append(now)
    failures[:] = [t for t in failures if now - t < 600]
    print(f"[ПРЕМИУМ-ЭМОДЗИ] Telegram отклонил сообщение, отправляю обычным: {error}")
    if len(failures) >= 3 and _state['on']:
        set_enabled(False)
        try:
            _orig['send_message'](ADMIN_ID, "⚠️ Премиум-эмодзи выключены автоматически: Telegram трижды за 10 минут отклонил "
                                            f"сообщения.\nПоследняя ошибка: {str(error)[:200]}\n\n"
                                            "Проверь, что у владельца бота есть Premium и что ID эмодзи верные. "
                                            "Включить обратно: /emoji on")
        except Exception as e:
            print(f"[ПРЕМИУМ-ЭМОДЗИ] не удалось написать админу: {e}")


def _stream_positions(args, kwargs):
    """Файлы и BytesIO среди аргументов с их текущей позицией, чтобы перемотать перед повторной отправкой."""
    found = []
    for item in list(args) + list(kwargs.values()):
        if hasattr(item, 'read') and hasattr(item, 'seek') and hasattr(item, 'tell'):
            try:
                found.append((item, item.tell()))
            except Exception:
                pass
    return found


def _make_wrapper(original, spec):
    def wrapper(*args, **kwargs):
        if not is_active():
            return original(*args, **kwargs)
        try:
            transformed = _transform(args, kwargs, spec)
        except Exception as e:
            print(f"[ПРЕМИУМ-ЭМОДЗИ] замена не вышла: {e}")
            transformed = None
        if transformed is None:
            return original(*args, **kwargs)
        positions = _stream_positions(args, kwargs)
        try:
            result = original(*transformed[0], **transformed[1])
            _state['failures'].clear()
            return result
        except Exception as e:
            if not _looks_like_emoji_error(e):
                raise
            _note_failure(e)
            for stream, position in positions:        # файл уже прочитан первой попыткой: без перемотки уйдёт пустым
                try:
                    stream.seek(position)
                except Exception:
                    pass
            return original(*args, **kwargs)          # то же сообщение, но с обычными эмодзи
    wrapper._premium_wrapped = True
    return wrapper


def install_premium_emoji():
    """Включает замену для всех исходящих сообщений. Вызывается один раз при запуске."""
    load_map()
    _state['on'] = get_kv('premium_emoji', '1') != '0'
    if vars(bot).get('_premium_installed'):         # смотрим только на реально записанный признак
        return
    _orig['send_message'] = bot.send_message
    for name, spec in METHODS.items():
        original = getattr(bot, name, None)
        if original is not None and not vars(original).get('_premium_wrapped'):
            setattr(bot, name, _make_wrapper(original, spec))
    bot._premium_installed = True
    print(f"[ПРЕМИУМ-ЭМОДЗИ] карта: {len(_state['map'])} эмодзи, "
          f"{'включены' if is_active() else 'не активны (нет карты или выключены)'}")


# =====================================================================
#  КОМАНДЫ АДМИНА
# =====================================================================
def _admin(message):
    return message.from_user is not None and message.from_user.id == ADMIN_ID


def _args(message):
    return (message.text or "").split()[1:]


def _pack_name(value):
    found = re.search(r"(?:t\.me|telegram\.me)/(?:addemoji|addstickers)/([A-Za-z0-9_]+)", value)
    if found:
        return found.group(1)
    return value if re.fullmatch(r"[A-Za-z0-9_]+", value) else None


def _after_map_change():
    load_map()
    if _state['map'] and get_kv('premium_emoji', '1') != '0':
        _state['on'] = True


def coverage_text():
    used = used_emojis()
    mapped = [e for e in used if e in _state['map']]
    missing = [e for e in used if e not in _state['map']]
    text = f"📊 Закрыто {len(mapped)} из {len(used)} эмодзи, которые использует бот."
    if missing:
        text += "\n❌ Не хватает: " + " ".join(missing)
    return text


def _status_text():
    on = "включены ✅" if is_active() else ("выключены ⛔" if _state['map'] else "ждут наборов (карта пуста)")
    buttons = ("иконки на кнопках: работают" if buttons_supported() else "иконки на кнопках: недоступны")
    if not PREMIUM_EMOJI_BUTTONS:
        buttons = "иконки на кнопках: выключены в настройках"
    return (f"✨ <b>Премиум-эмодзи</b>: {on}\nЭмодзи в карте: {len(_state['map'])}\n{buttons}\n\n{coverage_text()}\n\n"
            "Команды:\n/emojipack ссылка: добавить набор (t.me/addemoji/…)\n/emojipack ссылка replace: добавить и заменить уже выбранные\n"
            "/emojipick набор [страница]: показать картинки набора с номерами\n"
            "/emojinum набор 🔔 17 🔥 23: назначить картинки по номерам из /emojipick\n"
            "/emojialts 🔥: все картинки из наборов для эмодзи, /emojiuse 🔥 2: выбрать номер\n"
            "/emojimap 🎼 [значок]: обычное эмодзи и сразу за ним премиум-значок из пикера\n"
            "/emojiid: ID эмодзи из сообщения\n/emojiset 🎵 ID: задать вручную\n/emojialias 🎼 🎵: взять картинку другого эмодзи\n"
            "/emojilist: что заменено\n/emojitest: пробное сообщение\n/emoji on | off: включить или выключить\n/emojiremove ссылка: убрать один набор\n/emojiclear yes: очистить всю карту")


@bot.message_handler(commands=['emoji'])
def emoji_status_command(message):
    if not _admin(message):
        return
    args = _args(message)
    if args and args[0].lower() in ("on", "off"):
        if args[0].lower() == "on" and not _state['map']:
            bot.reply_to(message, "Карта пуста: сначала добавь набор командой /emojipack ссылка.")
            return
        set_enabled(args[0].lower() == "on")
    bot.send_message(message.chat.id, _status_text(), parse_mode='HTML')


_pack_cache = {}            # название набора -> (время, название, стикеры)


def _load_pack(name):
    cached = _pack_cache.get(name)
    if cached and time.time() - cached[0] < 600:
        return cached[1], cached[2]
    pack = bot.get_sticker_set(name)
    stickers = [s for s in (pack.stickers or []) if getattr(s, 'custom_emoji_id', None)]
    title = getattr(pack, 'title', name)
    _pack_cache[name] = (time.time(), title, stickers)
    return title, stickers


@bot.message_handler(commands=['emojipack'])
def emoji_pack_command(message):
    if not _admin(message):
        return
    args = _args(message)
    name = _pack_name(args[0]) if args else None
    if not name:
        bot.reply_to(message, "Пришли ссылку на набор эмодзи: /emojipack https://t.me/addemoji/НАЗВАНИЕ")
        return
    replace = len(args) > 1 and args[1].lower() == "replace"
    try:
        title, stickers = _load_pack(name)
    except Exception as e:
        bot.reply_to(message, f"⚠️ Не получилось прочитать набор «{h(name)}»: {h(str(e)[:150])}", parse_mode='HTML')
        return
    if not stickers:
        bot.reply_to(message, "Это обычные стикеры, а не набор эмодзи (у них нет custom_emoji_id). Нужна ссылка вида t.me/addemoji/…")
        return
    tags = [emoji_key(s.emoji or "") for s in stickers]
    counts = Counter(t for t in tags if t)
    # если почти все картинки подписаны одним эмодзи, автоматически сопоставлять нечего
    dominant = {t for t, n in counts.items() if len(stickers) >= 20 and n > len(stickers) * 0.3}
    not_emoji = sum(1 for t in tags if not t)
    used = set(used_emojis())
    added, kept, variants = [], 0, Counter()
    for number, (sticker, key) in enumerate(zip(stickers, tags)):
        if not key or key in dominant:
            continue
        # запоминаем все картинки для этого эмодзи: потом можно выбрать другую через /emojialts
        db("INSERT OR IGNORE INTO emoji_alts (emoji, custom_id, pack, ord) VALUES (?, ?, ?, ?)",
           (key, str(sticker.custom_emoji_id), name, number))
        variants[key] += 1
        if key in _state['map'] and not replace:
            kept += 1
            continue
        save_emoji(key, sticker.custom_emoji_id, name, replace=True)
        _state['map'][key] = str(sticker.custom_emoji_id)           # следующая картинка с тем же эмодзи пропустится
        added.append(key)
    _after_map_change()
    uniq = list(dict.fromkeys(added))
    text = (f"✅ Набор «{h(title)}»: картинок {len(stickers)}, новых эмодзи в карте {len(uniq)}, уже были заняты {kept}.")
    if uniq:
        text += "\n➕ " + " ".join(uniq)
    if not_emoji:
        text += f"\n⚠️ У {not_emoji} картинок метка не эмодзи (цифры, буквы и т.п.): пропущены."
    if dominant:
        text += (f"\n⚠️ Почти все картинки подписаны одним эмодзи ({' '.join(dominant)}), автоматически сопоставить нельзя. "
                 f"Выбирай вручную: /emojipick {name}")
    flags = [getattr(s, 'needs_repainting', None) for s in stickers]
    if any(f is not None for f in flags):
        text += (f"\n🎨 Подстраиваются под цвет текста: {sum(1 for f in flags if f)} из {len(stickers)}. "
                 "Остальные имеют свой постоянный цвет: белые значки на светлой теме могут быть плохо видны.")
    several = [e for e, n in variants.items() if n > 1 and e in used]
    if several:
        text += ("\n🔀 Для этих эмодзи в наборе несколько картинок, взята первая. Посмотреть и выбрать другую: "
                 "/emojialts 🔥\n" + " ".join(several[:30]))
    bot.send_message(message.chat.id, text + "\n\n" + coverage_text(), parse_mode='HTML')


PICK_PER_PAGE = 40


@bot.message_handler(commands=['emojipick'])
def emoji_pick_command(message):
    """Показывает картинки набора с номерами. Дальше: /emojinum набор 🔔 17 (назначить 17-ю картинку для 🔔)."""
    if not _admin(message):
        return
    args = _args(message)
    name = _pack_name(args[0]) if args else None
    if not name:
        bot.reply_to(message, "Формат: /emojipick НАЗВАНИЕ_НАБОРА [страница]. Покажу картинки набора с номерами.")
        return
    page = int(args[1]) if len(args) > 1 and args[1].isdigit() else 1
    try:
        title, stickers = _load_pack(name)
    except Exception as e:
        bot.reply_to(message, f"⚠️ Не получилось прочитать набор «{h(name)}»: {h(str(e)[:150])}", parse_mode='HTML')
        return
    pages = max(1, math.ceil(len(stickers) / PICK_PER_PAGE))
    page = max(1, min(page, pages))
    first = (page - 1) * PICK_PER_PAGE
    chunk = stickers[first:first + PICK_PER_PAGE]
    cells = [f"{first + i + 1} <tg-emoji emoji-id=\"{s.custom_emoji_id}\">⭐</tg-emoji>" for i, s in enumerate(chunk)]
    rows = ["   ".join(cells[i:i + 5]) for i in range(0, len(cells), 5)]
    footer = f"\n\nНазначить: /emojinum {name} 🔔 {first + 1} 🔥 {first + 2}"
    if page < pages:
        footer += f"\nДальше: /emojipick {name} {page + 1}"
    bot.send_message(message.chat.id, f"🎨 «{h(title)}»: картинки {first + 1}–{first + len(chunk)} из {len(stickers)}\n\n"
                     + "\n".join(rows) + footer, parse_mode='HTML')


@bot.message_handler(commands=['emojinum'])
def emoji_num_command(message):
    """/emojinum НАБОР 🔔 17 🔥 23: пары «эмодзи номер»."""
    if not _admin(message):
        return
    args = _args(message)
    name = _pack_name(args[0]) if args else None
    rest = args[1:]
    if not name or len(rest) < 2:
        bot.reply_to(message, "Формат: /emojinum НАБОР 🔔 17 🔥 23. Номера берутся из /emojipick НАБОР.")
        return
    try:
        title, stickers = _load_pack(name)
    except Exception as e:
        bot.reply_to(message, f"⚠️ Не получилось прочитать набор «{h(name)}»: {h(str(e)[:150])}", parse_mode='HTML')
        return
    done, problems = [], []
    for emoji, number in zip(rest[0::2], rest[1::2]):
        key = emoji_key(emoji)
        if not key or not number.isdigit() or not 1 <= int(number) <= len(stickers):
            problems.append(f"{emoji} {number}")
            continue
        save_emoji(key, stickers[int(number) - 1].custom_emoji_id, name)
        done.append(f"{key}→{number}")
    _after_map_change()
    answer = (f"✅ Запомнил: {' '.join(done)}" if done else "Ничего не запомнил.")
    if problems:
        answer += f"\n⚠️ Не подошли пары (нужно обычное эмодзи и номер от 1 до {len(stickers)}): " + ", ".join(problems)
    bot.reply_to(message, answer)


@bot.message_handler(commands=['emojialts'])
def emoji_alts_command(message):
    """Показывает все картинки из добавленных наборов для одного эмодзи: выбирай номер через /emojiuse."""
    if not _admin(message):
        return
    args = _args(message)
    base = emoji_key(args[0]) if args else None
    if not base:
        bot.reply_to(message, "Формат: /emojialts 🔥. Покажу все картинки из наборов для этого эмодзи.")
        return
    rows = db("SELECT custom_id, pack FROM emoji_alts WHERE emoji = ? ORDER BY pack, ord LIMIT 40", (base,), "all")
    if not rows:
        bot.reply_to(message, f"Для {base} в добавленных наборах картинок нет. Попробуй /emojipick, /emojimap или /emojialias.")
        return
    current = _state['map'].get(base)
    lines = [f"{i + 1}. <tg-emoji emoji-id=\"{cid}\">{base}</tg-emoji> {h(pack)}" + (" ✅ сейчас" if cid == current else "")
             for i, (cid, pack) in enumerate(rows)]
    bot.send_message(message.chat.id, f"🔀 Варианты для {base}:\n\n" + "\n".join(lines) + f"\n\nВыбрать: /emojiuse {base} НОМЕР",
                     parse_mode='HTML')


@bot.message_handler(commands=['emojiuse'])
def emoji_use_command(message):
    if not _admin(message):
        return
    args = _args(message)
    base = emoji_key(args[0]) if args else None
    if len(args) != 2 or not base or not args[1].isdigit():
        bot.reply_to(message, "Формат: /emojiuse 🔥 2 (номер из списка /emojialts 🔥)")
        return
    rows = db("SELECT custom_id, pack FROM emoji_alts WHERE emoji = ? ORDER BY pack, ord LIMIT 40", (base,), "all")
    number = int(args[1])
    if not 1 <= number <= len(rows):
        bot.reply_to(message, f"Номер должен быть от 1 до {len(rows)}.")
        return
    save_emoji(base, rows[number - 1][0], rows[number - 1][1])
    _after_map_change()
    bot.reply_to(message, f"✅ {base} теперь заменяется вариантом №{number}.")


def _last_emoji(segment):
    matches = CLUSTER_RE.findall(segment)
    return canon_key(matches[-1]) if matches else ""


@bot.message_handler(commands=['emojimap'])
def emoji_map_command(message):
    """/emojimap 🎼 [премиум-эмодзи] 💿 [премиум-эмодзи]: перед каждым премиум-эмодзи ставь обычное, которое оно заменит."""
    if not _admin(message):
        return
    text = message.text or ""
    entities = sorted((e for e in (message.entities or []) if e.type == "custom_emoji"), key=lambda e: e.offset)
    if not entities:
        bot.reply_to(message, "Формат: /emojimap 🎼 и сразу после него вставь премиум-эмодзи. Пар можно несколько: "
                              "/emojimap 🎼 [значок] 💿 [значок].")
        return
    units = text.encode("utf-16-le")
    done, skipped, previous_end = [], 0, 0
    for entity in entities:
        segment = units[previous_end * 2:entity.offset * 2].decode("utf-16-le", errors="ignore")
        previous_end = entity.offset + entity.length
        base = _last_emoji(segment)
        if not base:
            skipped += 1
            continue
        save_emoji(base, entity.custom_emoji_id, "вручную")
        done.append(base)
    _after_map_change()
    answer = f"✅ Запомнил: {' '.join(done)}" if done else "Не нашёл обычных эмодзи перед премиум-эмодзи."
    if skipped:
        answer += f"\nПропущено пар: {skipped} (перед значком нет обычного эмодзи)."
    bot.reply_to(message, answer)


@bot.message_handler(commands=['emojiid'])
def emoji_id_command(message):
    """Пришли /emojiid вместе с премиум-эмодзи (или ответь командой на сообщение с ними), бот назовёт их ID."""
    if not _admin(message):
        return
    candidates = [message] + ([message.reply_to_message] if message.reply_to_message else [])
    lines = []
    for item in candidates:
        text = item.text or item.caption or ""
        entities = (item.entities or []) + (getattr(item, 'caption_entities', None) or [])
        units = text.encode("utf-16-le")
        for entity in entities:
            if entity.type == "custom_emoji":
                fallback = units[entity.offset * 2:(entity.offset + entity.length) * 2].decode("utf-16-le")
                lines.append(f"{h(fallback)} → <code>{entity.custom_emoji_id}</code>")
    if not lines:
        bot.reply_to(message, "Не вижу премиум-эмодзи. Отправь /emojiid и рядом вставь нужные эмодзи (или ответь командой на сообщение с ними).")
        return
    bot.send_message(message.chat.id, "\n".join(lines) + "\n\nЗадать вручную: /emojiset 🎵 ID", parse_mode='HTML')


@bot.message_handler(commands=['emojiset'])
def emoji_set_command(message):
    if not _admin(message):
        return
    args = _args(message)
    if len(args) != 2 or not args[1].isdigit():
        bot.reply_to(message, "Формат: /emojiset 🎵 5368324170671202286")
        return
    key = emoji_key(args[0])
    if not key:
        bot.reply_to(message, "Первым должно идти обычное эмодзи (не цифра и не буква).")
        return
    save_emoji(key, args[1], "вручную")
    _after_map_change()
    bot.reply_to(message, f"✅ {key} теперь заменяется выбранным премиум-эмодзи.")


@bot.message_handler(commands=['emojialias'])
def emoji_alias_command(message):
    if not _admin(message):
        return
    args = _args(message)
    if len(args) != 2:
        bot.reply_to(message, "Формат: /emojialias 🎼 🎵. Эмодзи 🎼 получит ту же картинку, что и 🎵.")
        return
    target, source = emoji_key(args[0]), emoji_key(args[1])
    if not target or source not in _state['map']:
        bot.reply_to(message, "Исходного эмодзи нет в карте. Сначала добавь набор или задай его через /emojiset.")
        return
    save_emoji(target, _state['map'][source], f"как {source}")
    _after_map_change()
    bot.reply_to(message, f"✅ {target} теперь выглядит как {source}.")


@bot.message_handler(commands=['emojilist'])
def emoji_list_command(message):
    if not _admin(message):
        return
    mapped = " ".join(sorted(_state['map']))
    bot.send_message(message.chat.id, f"{coverage_text()}\n\n✅ В карте ({len(_state['map'])}): {mapped or '—'}")


@bot.message_handler(commands=['emojitest'])
def emoji_test_command(message):
    """Пробное сообщение: если Premium активен, вместо обычных эмодзи будут премиум-картинки."""
    if not _admin(message):
        return
    sample = " ".join(sorted(_state['map'])) or "карта пуста"
    markup = types.InlineKeyboardMarkup()
    first = next(iter(sorted(_state['map'])), "🎵")
    markup.add(types.InlineKeyboardButton(f"{first} Кнопка с иконкой", callback_data="noop"))
    bot.send_message(message.chat.id, f"🧪 Проверка премиум-эмодзи:\n\n{sample}", reply_markup=markup)


@bot.message_handler(commands=['emojiremove'])
def emoji_remove_command(message):
    """/emojiremove ссылка: убирает из карты все эмодзи, взятые из этого набора (остальные наборы остаются)."""
    if not _admin(message):
        return
    args = _args(message)
    name = _pack_name(args[0]) if args else None
    if not name:
        bot.reply_to(message, "Пришли ссылку на набор, который нужно убрать: /emojiremove https://t.me/addemoji/НАЗВАНИЕ")
        return
    in_map = db("SELECT COUNT(*) FROM emoji_map WHERE lower(pack) = lower(?)", (name,), "one")[0]
    in_alts = db("SELECT COUNT(*) FROM emoji_alts WHERE lower(pack) = lower(?)", (name,), "one")[0]
    if not in_map and not in_alts:
        packs = [row[0] for row in db("SELECT DISTINCT pack FROM emoji_map WHERE pack != ''", fetch="all")]
        bot.reply_to(message, f"В карте нет набора «{h(name)}»." + ("\nСейчас есть: " + ", ".join(h(p) for p in packs) if packs else ""),
                     parse_mode='HTML')
        return
    db("DELETE FROM emoji_map WHERE lower(pack) = lower(?)", (name,))
    db("DELETE FROM emoji_alts WHERE lower(pack) = lower(?)", (name,))
    _pack_cache.pop(name, None)
    _after_map_change()
    rest = "" if _state['map'] else "\nКарта пуста: бот будет использовать обычные эмодзи."
    bot.send_message(message.chat.id, f"🧹 Набор «{h(name)}» убран: удалено замен {in_map}, вариантов {in_alts}.{rest}\n\n{coverage_text()}",
                     parse_mode='HTML')


@bot.message_handler(commands=['emojiclear'])
def emoji_clear_command(message):
    if not _admin(message):
        return
    if _args(message)[:1] != ["yes"]:
        bot.reply_to(message, "Это очистит всю карту эмодзи. Подтверди: /emojiclear yes")
        return
    db("DELETE FROM emoji_map")
    db("DELETE FROM emoji_alts")
    load_map()
    bot.reply_to(message, "🧹 Карта очищена, бот снова использует обычные эмодзи.")
