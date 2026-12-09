"""Render a localized, shareable music profile card."""
from collections import Counter
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from achievements import ACHIEVEMENTS, streaks
from config import BOT_USERNAME
from database import count_favorites, db, get_lang, get_stats, user_playlists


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


def _draw_card(stats, lang, bot_username):
    labels = _TEXT.get(lang, _TEXT['ru'])
    width, height = 1024, 1536

    # A subtle navy gradient keeps the card readable in Telegram dark mode.
    gradient = Image.new('RGB', (1, height))
    pixels = gradient.load()
    for y in range(height):
        t = y / height
        color = tuple(int(a * (1 - t) + b * t) for a, b in zip((10, 12, 20), (17, 20, 36)))
        pixels[0, y] = color
    image = gradient.resize((width, height), Image.Resampling.BICUBIC)

    glow = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((520, -220, 1230, 480), fill=(103, 65, 255, 95))
    gd.ellipse((-380, 720, 440, 1500), fill=(0, 191, 255, 45))
    gd.ellipse((560, 990, 1220, 1640), fill=(177, 52, 226, 48))
    image = Image.alpha_composite(image.convert('RGBA'), glow.filter(ImageFilter.GaussianBlur(105)))
    draw = ImageDraw.Draw(image)

    def rounded(box, radius, fill, outline=None, outline_width=1):
        draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=outline_width)

    def text(x, y, value, size, color, bold=False, anchor=None):
        draw.text((x, y), str(value), font=_font(size, bold), fill=color, anchor=anchor)

    rounded((30, 30, width - 30, height - 30), 46, (13, 16, 28, 110), (111, 121, 171, 90), 2)
    rounded((70, 72, 475, 126), 26, (34, 39, 61, 220), (118, 130, 180, 90))
    text(94, 88, 'MUSIC BOT  /  PROFILE RECAP', 20, (202, 209, 235), True)
    text(72, 176, labels['title'], 65, (248, 249, 255), True)
    text(74, 263, labels['subtitle'], 48, (177, 187, 217), True)
    text(76, 336, labels['tagline'], 20, (141, 153, 183))

    # Vinyl disc and equalizer symbol.
    draw.ellipse((354, 400, 670, 716), fill=(20, 23, 39, 235), outline=(104, 119, 190, 170), width=3)
    draw.ellipse((381, 427, 643, 689), outline=(90, 101, 144, 115), width=2)
    draw.ellipse((409, 455, 615, 661), outline=(90, 101, 144, 100), width=2)
    draw.ellipse((438, 484, 586, 632), fill=(42, 43, 74, 255), outline=(141, 115, 255, 210), width=3)
    draw.ellipse((479, 525, 545, 591), fill=(126, 91, 255, 255))
    draw.ellipse((503, 549, 521, 567), fill=(230, 233, 255, 230))
    for i, bar_height in enumerate((34, 66, 94, 52, 116, 72, 42)):
        x = 432 + i * 25
        rounded((x, 558 - bar_height // 2, x + 12, 558 + bar_height // 2), 6,
                (204, 139, 255, 245) if i in (2, 4) else (147, 181, 255, 240))
    for cx, cy, radius, color in (
        (330, 470, 8, (86, 220, 255, 230)), (690, 540, 7, (194, 129, 255, 230)),
        (390, 716, 6, (123, 165, 255, 220)), (650, 696, 5, (86, 220, 255, 220)),
    ):
        draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=color)

    text(72, 755, labels['totals'], 24, (173, 184, 218), True)
    cards = (
        (72, 805, labels['tracks'], stats['tracks'], (123, 123, 255, 255)),
        (526, 805, labels['playlists'], stats['playlists'], (69, 205, 244, 255)),
        (72, 1005, labels['favorites'], stats['favorites'], (213, 106, 238, 255)),
        (526, 1005, labels['streak'], stats['streak'], (117, 207, 165, 255)),
    )
    meter_heights = (24, 38, 29, 52, 34, 46, 28, 40)
    for x, y, label, value, accent in cards:
        rounded((x, y, x + 426, y + 174), 28, (28, 33, 51, 238), (90, 102, 143, 110), 2)
        rounded((x + 22, y + 24, x + 31, y + 150), 5, accent)
        label_font = _font(18, True)
        while draw.textbbox((0, 0), label, font=label_font)[2] > 350 and label_font.size > 13:
            label_font = _font(label_font.size - 1, True)
        draw.text((x + 52, y + 28), label, font=label_font, fill=(176, 187, 215))
        text(x + 52, y + 66, f"{int(value):,}".replace(',', ' '), 74, (249, 250, 255), True)
        for j, bar_height in enumerate(meter_heights):
            bx = x + 278 + j * 15
            rounded((bx, y + 143 - bar_height, bx + 7, y + 143), 4,
                    (accent[0], accent[1], accent[2], 100 + j * 15))

    rounded((72, 1210, 952, 1400), 30, (26, 31, 49, 240), (95, 106, 150, 115), 2)
    rounded((98, 1236, 236, 1374), 22, (77, 58, 139, 255))
    draw.ellipse((116, 1246, 235, 1365), fill=(111, 83, 211, 255))
    draw.ellipse((150, 1261, 257, 1368), fill=(28, 194, 220, 210))
    draw.ellipse((121, 1301, 221, 1401), fill=(206, 80, 196, 200))
    text(270, 1244, labels['top_artist'], 19, (168, 180, 211), True)
    artist = stats['top_artist'] or labels['no_artist']
    artist_font = _font(42, True)
    while draw.textbbox((0, 0), artist, font=artist_font)[2] > 460 and artist_font.size > 22:
        artist_font = _font(artist_font.size - 2, True)
    draw.text((270, 1290), artist, font=artist_font, fill=(250, 250, 255))
    hint_font = _font(16)
    while draw.textbbox((0, 0), labels['top_hint'], font=hint_font)[2] > 460 and hint_font.size > 12:
        hint_font = _font(hint_font.size - 1)
    draw.text((270, 1350), labels['top_hint'], font=hint_font, fill=(165, 176, 207))

    # Achievement total is a small secondary detail, without competing with the main stats.
    rounded((760, 1236, 930, 1374), 22, (55, 48, 86, 245), (127, 105, 208, 155))
    draw.ellipse((828, 1250, 862, 1284), fill=(245, 194, 93, 255))
    draw.polygon(((845, 1256), (850, 1267), (862, 1268), (853, 1276), (856, 1287),
                  (845, 1280), (834, 1287), (837, 1276), (828, 1268), (840, 1267)),
                 fill=(92, 63, 135, 255))
    achievement_font = _font(12, True)
    draw.text((845, 1294), labels['achievements'], font=achievement_font,
              fill=(208, 197, 235), anchor='mt')
    text(845, 1322, f"{stats['achievements']}/{len(ACHIEVEMENTS)}", 23,
         (244, 233, 255), True, anchor='mt')

    username = str(bot_username or '@anchelletmusic_bot').strip()
    if username and not username.startswith('@'):
        username = '@' + username
    text(74, 1442, username, 20, (177, 187, 218), True)
    text(950, 1441, labels['motto'], 15, (132, 145, 183), True, anchor='ra')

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
    return _draw_card(stats, get_lang(user_id), BOT_USERNAME)
