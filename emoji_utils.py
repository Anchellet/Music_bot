"""Unicode emoji parsing and canonicalization helpers."""
import re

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


