"""Render a localized, shareable music profile card."""
from collections import Counter
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from telebot import types

from achievements import ACHIEVEMENTS, streaks
from config import BOT_USERNAME
from database import count_favorites, db, get_kv, get_lang, get_stats, set_kv, user_playlists
from texts import tl


_TEXT = {
    'ru': {
        'title': '\u0422\u0412\u041e\u042f \u041c\u0423\u0417\u042b\u041a\u0410',
        'subtitle': '\u0412 \u0422\u0412\u041e\u0418\u0425 \u0426\u0418\u0424\u0420\u0410\u0425',
        'tagline': '\u0422\u0412\u041e\u0419 \u041c\u0423\u0417\u042b\u041a\u0410\u041b\u042c\u041d\u042b\u0419 \u041f\u041e\u0420\u0422\u0420\u0415\u0422',
        'totals': '\u0422\u0412\u041e\u0418 \u0418\u0422\u041e\u0413\u0418',
        'tracks': '\u0422\u0420\u0415\u041a\u041e\u0412 \u0421\u041a\u0410\u0427\u0410\u041d\u041e',
        'favorites': '\u0412 \u0418\u0417\u0411\u0420\u0410\u041d\u041d\u041e\u041c',
        'playlists': '\u041f\u041b\u0415\u0419\u041b\u0418\u0421\u0422\u041e\u0412',
        'streak': '\u0414\u041d\u0415\u0419 \u041f\u041e\u0414\u0420\u042f\u0414',
        'top_artist': '\u0422\u0412\u041e\u0419 \u0422\u041e\u041f-\u0418\u0421\u041f\u041e\u041b\u041d\u0418\u0422\u0415\u041b\u042c',
        'top_hint': '\u0427\u0430\u0449\u0435 \u0432\u0441\u0435\u0433\u043e \u0432\u0441\u0442\u0440\u0435\u0447\u0430\u043b\u0441\u044f \u0432 \u0438\u0441\u0442\u043e\u0440\u0438\u0438',
        'no_artist': '\u041f\u043e\u043a\u0430 \u043d\u0435\u0442 \u0434\u0430\u043d\u043d\u044b\u0445',
        'achievements': '\u0414\u041e\u0421\u0422\u0418\u0416\u0415\u041d\u0418\u042f',
        'motto': '\u0421\u041b\u0423\u0428\u0410\u0419  \u2022  \u0418\u0429\u0418  \u2022  \u041f\u041e\u0412\u0422\u041e\u0420\u042f\u0419',
    },
    'en': {
        'title': 'YOUR MUSIC', 'subtitle': 'IN YOUR NUMBERS',
        'tagline': 'YOUR PERSONAL MUSIC PORTRAIT', 'totals': 'YOUR RECAP',
        'tracks': 'TRACKS DOWNLOADED', 'favorites': 'IN FAVORITES',
        'playlists': 'PLAYLISTS', 'streak': 'DAY STREAK',
        'top_artist': 'YOUR TOP ARTIST', 'top_hint': 'Most common in your listening history',
        'no_artist': 'Not enough data yet', 'achievements': 'ACHIEVEMENTS',
        'motto': 'LISTEN  \u2022  DISCOVER  \u2022  REPEAT',
    },
    'uk': {
        'title': '\u0422\u0412\u041e\u042f \u041c\u0423\u0417\u0418\u041a\u0410',
        'subtitle': '\u0423 \u0422\u0412\u041e\u0407\u0425 \u0426\u0418\u0424\u0420\u0410\u0425',
        'tagline': '\u0422\u0412\u0406\u0419 \u041c\u0423\u0417\u0418\u0427\u041d\u0418\u0419 \u041f\u041e\u0420\u0422\u0420\u0415\u0422',
        'totals': '\u0422\u0412\u041e\u0407 \u041f\u0406\u0414\u0421\u0423\u041c\u041a\u0418',
        'tracks': '\u0422\u0420\u0415\u041a\u0406\u0412 \u0417\u0410\u0412\u0410\u041d\u0422\u0410\u0416\u0415\u041d\u041e',
        'favorites': '\u0423 \u0412\u0418\u0411\u0420\u0410\u041d\u041e\u041c\u0423',
        'playlists': '\u041f\u041b\u0415\u0419\u041b\u0418\u0421\u0422\u0406\u0412',
        'streak': '\u0414\u041d\u0406\u0412 \u041f\u041e\u0421\u041f\u0406\u041b\u042c',
        'top_artist': '\u0422\u0412\u0406\u0419 \u0422\u041e\u041f-\u0412\u0418\u041a\u041e\u041d\u0410\u0412\u0415\u0426\u042c',
        'top_hint': '\u041d\u0430\u0439\u0447\u0430\u0441\u0442\u0456\u0448\u0435 \u0442\u0440\u0430\u043f\u043b\u044f\u0432\u0441\u044f \u0432 \u0456\u0441\u0442\u043e\u0440\u0456\u0457',
        'no_artist': '\u041f\u043e\u043a\u0438 \u043d\u0435\u043c\u0430\u0454 \u0434\u0430\u043d\u0438\u0445',
        'achievements': '\u0412\u0406\u0414\u0417\u041d\u0410\u041a\u0418',
        'motto': '\u0421\u041b\u0423\u0425\u0410\u0419  \u2022  \u0412\u0406\u0414\u041a\u0420\u0418\u0412\u0410\u0419  \u2022  \u041f\u041e\u0412\u0422\u041e\u0420\u042e\u0419',
    },
}

_THEMES = ('neon', 'minimal', 'retro')
_THEME_NAMES = {
    'ru': {'neon': '\u2728 \u041d\u0435\u043e\u043d', 'minimal': '\u25fb \u041c\u0438\u043d\u0438\u043c\u0430\u043b\u0438\u0437\u043c', 'retro': '\U0001f7e0 \u0420\u0435\u0442\u0440\u043e'},
    'en': {'neon': '\u2728 Neon', 'minimal': '\u25fb Minimal', 'retro': '\U0001f7e0 Retro'},
    'uk': {'neon': '\u2728 \u041d\u0435\u043e\u043d', 'minimal': '\u25fb \u041c\u0456\u043d\u0456\u043c\u0430\u043b\u0456\u0437\u043c', 'retro': '\U0001f7e0 \u0420\u0435\u0442\u0440\u043e'},
}
_THEME_UI = {
    'ru': ('\u0412\u044b\u0431\u0435\u0440\u0438 \u043e\u0444\u043e\u0440\u043c\u043b\u0435\u043d\u0438\u0435 \u043a\u0430\u0440\u0442\u043e\u0447\u043a\u0438',
           '\u0412\u044b\u0431\u0440\u0430\u043d\u043d\u0430\u044f \u0442\u0435\u043c\u0430 \u0441\u043e\u0445\u0440\u0430\u043d\u0438\u0442\u0441\u044f \u0434\u043b\u044f \u0431\u0443\u0434\u0443\u0449\u0438\u0445 \u043a\u0430\u0440\u0442\u043e\u0447\u0435\u043a.'),
    'en': ('Choose a card style', 'Your choice will be saved for future cards.'),
    'uk': ('\u041e\u0431\u0435\u0440\u0438 \u043e\u0444\u043e\u0440\u043c\u043b\u0435\u043d\u043d\u044f \u043a\u0430\u0440\u0442\u043a\u0438',
           '\u041e\u0431\u0440\u0430\u043d\u0430 \u0442\u0435\u043c\u0430 \u0437\u0431\u0435\u0440\u0435\u0436\u0435\u0442\u044c\u0441\u044f \u0434\u043b\u044f \u043c\u0430\u0439\u0431\u0443\u0442\u043d\u0456\u0445 \u043a\u0430\u0440\u0442\u043e\u043a.'),
}

_PALETTES = {
    'neon': {
        'bg_start': (10, 12, 20), 'bg_end': (17, 20, 36),
        'frame': (13, 16, 28, 110),
        'glows': [((520, -220, 1230, 480), (103, 65, 255, 95)), ((-380, 720, 440, 1500), (0, 191, 255, 45)), ((560, 990, 1220, 1640), (177, 52, 226, 48))],
        'border': (111, 121, 171, 90), 'badge': (34, 39, 61, 220), 'badge_border': (118, 130, 180, 90),
        'primary': (248, 249, 255), 'secondary': (177, 187, 217), 'muted': (141, 153, 183),
        'card': (28, 33, 51, 238), 'card_border': (90, 102, 143, 110),
        'vinyl': (20, 23, 39, 235), 'vinyl_ring': (90, 101, 144, 115), 'vinyl_center': (42, 43, 74, 255),
        'vinyl_accent': (141, 115, 255, 210), 'vinyl_label': (126, 91, 255, 255), 'hole': (230, 233, 255, 230),
        'accents': [(123, 123, 255, 255), (69, 205, 244, 255), (213, 106, 238, 255), (117, 207, 165, 255)],
        'artist': (26, 31, 49, 240), 'cover': (77, 58, 139, 255), 'cover_shapes': [(111, 83, 211, 255), (28, 194, 220, 210), (206, 80, 196, 200)],
        'achievement': (55, 48, 86, 245), 'achievement_border': (127, 105, 208, 155),
        'detail': (165, 176, 207), 'footer': (177, 187, 218), 'motto': (132, 145, 183),
    },
    'minimal': {
        'bg_start': (244, 246, 250), 'bg_end': (224, 230, 240),
        'frame': (250, 251, 253, 95),
        'glows': [((580, -150, 1180, 430), (121, 143, 196, 34)), ((-240, 900, 400, 1500), (120, 157, 184, 28))],
        'border': (100, 115, 145, 90), 'badge': (230, 234, 241, 235), 'badge_border': (170, 179, 196, 180),
        'primary': (29, 36, 51), 'secondary': (69, 81, 103), 'muted': (93, 105, 126),
        'card': (250, 251, 253, 245), 'card_border': (183, 192, 207, 210),
        'vinyl': (226, 231, 240, 240), 'vinyl_ring': (150, 163, 183, 170), 'vinyl_center': (203, 212, 228, 255),
        'vinyl_accent': (105, 126, 165, 220), 'vinyl_label': (111, 132, 174, 255), 'hole': (247, 249, 252, 255),
        'accents': [(109, 124, 170, 255), (73, 147, 166, 255), (151, 129, 158, 255), (89, 139, 124, 255)],
        'artist': (250, 251, 253, 245), 'cover': (103, 119, 152, 255), 'cover_shapes': [(126, 146, 183, 255), (101, 168, 177, 210), (175, 151, 166, 200)],
        'achievement': (236, 237, 244, 255), 'achievement_border': (182, 183, 198, 220),
        'detail': (87, 100, 121), 'footer': (69, 81, 103), 'motto': (103, 116, 138),
    },
    'retro': {
        'bg_start': (43, 27, 24), 'bg_end': (88, 49, 34),
        'frame': (43, 27, 24, 105),
        'glows': [((560, -150, 1230, 500), (222, 113, 48, 80)), ((-300, 850, 420, 1500), (179, 87, 54, 45))],
        'border': (223, 167, 107, 125), 'badge': (75, 47, 36, 235), 'badge_border': (200, 145, 86, 150),
        'primary': (255, 239, 211), 'secondary': (231, 195, 153), 'muted': (195, 151, 112),
        'card': (82, 50, 38, 242), 'card_border': (184, 125, 75, 155),
        'vinyl': (57, 35, 29, 245), 'vinyl_ring': (171, 106, 63, 165), 'vinyl_center': (107, 60, 42, 255),
        'vinyl_accent': (241, 168, 88, 220), 'vinyl_label': (211, 109, 62, 255), 'hole': (255, 224, 178, 255),
        'accents': [(236, 116, 82, 255), (239, 174, 73, 255), (149, 171, 114, 255), (196, 109, 82, 255)],
        'artist': (75, 45, 35, 242), 'cover': (129, 70, 47, 255), 'cover_shapes': [(195, 100, 59, 255), (225, 160, 76, 215), (146, 80, 58, 210)],
        'achievement': (92, 59, 43, 250), 'achievement_border': (221, 158, 83, 180),
        'detail': (226, 187, 147), 'footer': (234, 195, 154), 'motto': (198, 155, 117),
    },
}


def get_card_theme(user_id):
    theme = get_kv(f'profile_card_theme_{user_id}', 'neon')
    return theme if theme in _THEMES else 'neon'


def set_card_theme(user_id, theme):
    if theme not in _THEMES:
        return False
    set_kv(f'profile_card_theme_{user_id}', theme)
    return True


def profile_theme_view(user_id):
    lang = get_lang(user_id)
    labels = _THEME_NAMES.get(lang, _THEME_NAMES['ru'])
    title, hint = _THEME_UI.get(lang, _THEME_UI['ru'])
    current = get_card_theme(user_id)
    markup = types.InlineKeyboardMarkup(row_width=1)
    for theme in _THEMES:
        marker = '\u2713 ' if theme == current else ''
        markup.add(types.InlineKeyboardButton(marker + labels[theme], callback_data=f'profile_theme_{theme}'))
    markup.add(types.InlineKeyboardButton(tl(lang, 'back'), callback_data='profile_back'))
    return f'<b>{title}</b>\n\n{hint}', markup

_FONT_CANDIDATES = {
    False: (r'C:\Windows\Fonts\arial.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'),
    True: (r'C:\Windows\Fonts\arialbd.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'),
}


def _font(size, bold=False):
    for candidate in _FONT_CANDIDATES[bool(bold)]:
        if Path(candidate).is_file():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def _top_artist(user_id):
    """Find a frequently downloaded artist among up to 200 most common tracks."""
    rows = db(
        "SELECT query, COUNT(*) AS plays, MAX(id) AS last_id FROM history "
        "WHERE user_id = ? AND instr(query, ' - ') > 0 "
        "GROUP BY query ORDER BY plays DESC, last_id DESC LIMIT 200",
        (user_id,), 'all',
    )
    counts = Counter()
    for query, plays, _last_id in rows:
        artist = str(query or '').rsplit(' - ', 1)[0].strip()
        if artist:
            counts[artist] += int(plays or 0)
    return counts.most_common(1)[0][0] if counts else ''


def _draw_card(stats, lang, bot_username, theme_name='neon'):
    labels = _TEXT.get(lang, _TEXT['ru'])
    theme = _PALETTES.get(theme_name, _PALETTES['neon'])
    width, height = 1024, 1536

    # A subtle navy gradient keeps the card readable in Telegram dark mode.
    gradient = Image.new('RGB', (1, height))
    pixels = gradient.load()
    for y in range(height):
        t = y / height
        color = tuple(int(a * (1 - t) + b * t) for a, b in zip(theme['bg_start'], theme['bg_end']))
        pixels[0, y] = color
    image = gradient.resize((width, height), Image.Resampling.BICUBIC)

    glow = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for box, color in theme['glows']:
        gd.ellipse(box, fill=color)
    image = Image.alpha_composite(image.convert('RGBA'), glow.filter(ImageFilter.GaussianBlur(105)))
    draw = ImageDraw.Draw(image)

    def rounded(box, radius, fill, outline=None, outline_width=1):
        draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=outline_width)

    def text(x, y, value, size, color, bold=False, anchor=None):
        draw.text((x, y), str(value), font=_font(size, bold), fill=color, anchor=anchor)

    rounded((30, 30, width - 30, height - 30), 46, theme['frame'], theme['border'], 2)
    rounded((70, 72, 475, 126), 26, theme['badge'], theme['badge_border'])
    text(94, 88, 'MUSIC BOT  /  PROFILE RECAP', 20, theme['secondary'], True)
    text(72, 176, labels['title'], 65, theme['primary'], True)
    text(74, 263, labels['subtitle'], 48, theme['secondary'], True)
    text(76, 336, labels['tagline'], 20, theme['muted'])

    # Vinyl disc and equalizer symbol.
    draw.ellipse((354, 400, 670, 716), fill=theme['vinyl'], outline=theme['vinyl_accent'], width=3)
    draw.ellipse((381, 427, 643, 689), outline=theme['vinyl_ring'], width=2)
    draw.ellipse((409, 455, 615, 661), outline=theme['vinyl_ring'], width=2)
    draw.ellipse((438, 484, 586, 632), fill=theme['vinyl_center'], outline=theme['vinyl_accent'], width=3)
    draw.ellipse((479, 525, 545, 591), fill=theme['vinyl_label'])
    draw.ellipse((503, 549, 521, 567), fill=theme['hole'])
    for i, bar_height in enumerate((34, 66, 94, 52, 116, 72, 42)):
        x = 432 + i * 25
        rounded((x, 558 - bar_height // 2, x + 12, 558 + bar_height // 2), 6,
                theme['accents'][1] if i in (2, 4) else theme['accents'][0])
    orbit_colors = (theme['accents'][1], theme['accents'][2], theme['accents'][0], theme['accents'][1])
    for (cx, cy, radius), color in zip(((330, 470, 8), (690, 540, 7), (390, 716, 6), (650, 696, 5)), orbit_colors):
        draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=color)

    text(72, 755, labels['totals'], 24, theme['secondary'], True)
    cards = (
        (72, 805, labels['tracks'], stats['tracks'], theme['accents'][0]),
        (526, 805, labels['playlists'], stats['playlists'], theme['accents'][1]),
        (72, 1005, labels['favorites'], stats['favorites'], theme['accents'][2]),
        (526, 1005, labels['streak'], stats['streak'], theme['accents'][3]),
    )
    meter_heights = (24, 38, 29, 52, 34, 46, 28, 40)
    for x, y, label, value, accent in cards:
        rounded((x, y, x + 426, y + 174), 28, theme['card'], theme['card_border'], 2)
        rounded((x + 22, y + 24, x + 31, y + 150), 5, accent)
        label_font = _font(18, True)
        while draw.textbbox((0, 0), label, font=label_font)[2] > 350 and label_font.size > 13:
            label_font = _font(label_font.size - 1, True)
        draw.text((x + 52, y + 28), label, font=label_font, fill=theme['secondary'])
        text(x + 52, y + 66, f"{int(value):,}".replace(',', ' '), 74, theme['primary'], True)
        for j, bar_height in enumerate(meter_heights):
            bx = x + 278 + j * 15
            rounded((bx, y + 143 - bar_height, bx + 7, y + 143), 4,
                    (accent[0], accent[1], accent[2], 100 + j * 15))

    rounded((72, 1210, 952, 1400), 30, theme['artist'], theme['card_border'], 2)
    rounded((98, 1236, 236, 1374), 22, theme['cover'])
    draw.ellipse((116, 1246, 235, 1365), fill=theme['cover_shapes'][0])
    draw.ellipse((150, 1261, 257, 1368), fill=theme['cover_shapes'][1])
    draw.ellipse((121, 1301, 221, 1401), fill=theme['cover_shapes'][2])
    text(270, 1244, labels['top_artist'], 19, theme['secondary'], True)
    artist = stats['top_artist'] or labels['no_artist']
    artist_font = _font(42, True)
    while draw.textbbox((0, 0), artist, font=artist_font)[2] > 460 and artist_font.size > 22:
        artist_font = _font(artist_font.size - 2, True)
    draw.text((270, 1290), artist, font=artist_font, fill=theme['primary'])
    hint_font = _font(16)
    while draw.textbbox((0, 0), labels['top_hint'], font=hint_font)[2] > 460 and hint_font.size > 12:
        hint_font = _font(hint_font.size - 1)
    draw.text((270, 1350), labels['top_hint'], font=hint_font, fill=theme['detail'])

    # Achievement total is a small secondary detail, without competing with the main stats.
    rounded((760, 1236, 930, 1374), 22, theme['achievement'], theme['achievement_border'])
    draw.ellipse((828, 1250, 862, 1284), fill=theme['accents'][1])
    draw.polygon(((845, 1256), (850, 1267), (862, 1268), (853, 1276), (856, 1287),
                  (845, 1280), (834, 1287), (837, 1276), (828, 1268), (840, 1267)),
                 fill=theme['achievement'])
    achievement_font = _font(12, True)
    draw.text((845, 1294), labels['achievements'], font=achievement_font,
              fill=theme['secondary'], anchor='mt')
    text(845, 1322, f"{stats['achievements']}/{len(ACHIEVEMENTS)}", 23,
         theme['primary'], True, anchor='mt')

    username = str(bot_username or '@anchelletmusic_bot').strip()
    if username and not username.startswith('@'):
        username = '@' + username
    text(74, 1442, username, 20, theme['footer'], True)
    text(950, 1441, labels['motto'], 15, theme['motto'], True, anchor='ra')

    output = BytesIO()
    image.convert('RGB').save(output, format='PNG', optimize=True)
    output.seek(0)
    output.name = 'profile_stats.png'
    return output


def render_profile_card(user_id):
    """Collect live profile totals and return the rendered PNG stream."""
    achieved = db('SELECT COUNT(*) FROM achievements WHERE user_id = ?', (user_id,), 'one')[0]
    stats = {
        'tracks': get_stats(user_id),
        'favorites': count_favorites(user_id),
        'playlists': len(user_playlists(user_id)),
        'streak': streaks(user_id)[0],
        'achievements': achieved,
        'top_artist': _top_artist(user_id),
    }
    return _draw_card(stats, get_lang(user_id), BOT_USERNAME, get_card_theme(user_id))
