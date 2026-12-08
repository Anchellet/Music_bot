"""Все тексты бота на русском, английском и украинском."""

DEFAULT_LANG = 'ru'


LANGS = {'ru': '🇷🇺 Русский', 'en': '🇬🇧 English', 'uk': '🇺🇦 Українська'}


LANG_ORDER = ('ru', 'en', 'uk')


from texts_data import _T

TEXTS = {code: {key: values[i] for key, values in _T.items()} for i, code in enumerate(LANG_ORDER)}


MENU_KEYS = ('m_search', 'm_shazam', 'm_edit', 'm_playlists', 'm_suggest', 'm_quiz', 'm_profile', 'm_top', 'm_help', 'm_more', 'm_menu')


# любая кнопка меню на любом языке -> действие
MENU_LOOKUP = {TEXTS[code][key]: key for code in LANG_ORDER for key in MENU_KEYS}


# Прежние подписи кнопок: у людей в чате может висеть старая клавиатура, и её кнопки должны продолжать работать
LEGACY_MENU_LABELS = {
    'm_search': ("🎵 Поиск музыки", "🎵 Music search", "🎵 Пошук музики"),
    'm_shazam': ("🎤 Shazam (по аудио)", "🎤 Shazam (by audio)", "🎤 Shazam (за аудіо)"),
    'm_edit': ("✏️ Редактировать названия", "✏️ Edit track names", "✏️ Редагувати назви"),
    'm_suggest': ("💡 Предложения послушать", "💡 Suggestions for you", "💡 Пропозиції послухати"),
    'm_profile': ("👤 Мой профиль", "👤 My profile", "👤 Мій профіль"),
    'm_top': ("🔥 Топ запросов", "🔥 Top requests", "🔥 Топ запитів"),
}
for _key, _labels in LEGACY_MENU_LABELS.items():
    for _label in _labels:
        MENU_LOOKUP.setdefault(_label, _key)
# кнопка с премиум-иконкой приходит без эмодзи в начале («Найти музыку» вместо «🎵 Найти музыку»): понимаем и такую подпись
for _label, _key in list(MENU_LOOKUP.items()):
    _plain = _label[next((i for i, c in enumerate(_label) if c.isalnum()), len(_label)):].strip()
    if _plain:
        MENU_LOOKUP.setdefault(_plain, _key)


def tl(lang, key, **kw):
    """Текст по ключу на нужном языке (если перевода нет, берём русский)."""
    text = TEXTS.get(lang, TEXTS[DEFAULT_LANG]).get(key) or TEXTS[DEFAULT_LANG][key]
    return text.format(**kw) if kw else text


COMMAND_TEXTS = {
    'ru': [
        ("start", "Запустить бота"),
        ("help", "Как пользоваться"),
        ("song", "Найти трек по названию (для групп)"),
        ("lang", "Выбрать язык"),
        ("artist", "Информация об исполнителе"),
        ("playlist", "Мои плейлисты и общий плейлист группы"),
        ("add", "Добавить трек в плейлист группы (ответом на аудио)"),
        ("suggest", "Что послушать: подборка для тебя"),
        ("achievements", "Мои достижения"),
        ("quiz", "Музыкальная викторина"),
        ("quizsettings", "Настройки викторины"),
        ("quiztop", "Рейтинг викторины"),
        ("duel", "Дуэль с другом"),
        ("recap", "Итоги недели и месяца"),
        ("cancel", "Отменить действие"),
    ],
    'en': [
        ("start", "Start the bot"),
        ("help", "How to use"),
        ("song", "Find a track by name (for groups)"),
        ("lang", "Choose language"),
        ("artist", "Artist info and top tracks"),
        ("playlist", "Your playlists or the group's shared one"),
        ("add", "Add a track to the group playlist (reply to audio)"),
        ("suggest", "What to listen to: picks for you"),
        ("achievements", "My achievements"),
        ("quiz", "Music quiz"),
        ("quizsettings", "Quiz settings"),
        ("quiztop", "Quiz leaderboard"),
        ("duel", "Duel a friend"),
        ("recap", "Your week and month recap"),
        ("cancel", "Cancel the action"),
    ],
    'uk': [
        ("start", "Запустити бота"),
        ("help", "Як користуватися"),
        ("song", "Знайти трек за назвою (для груп)"),
        ("lang", "Обрати мову"),
        ("artist", "Інформація про виконавця"),
        ("playlist", "Мої плейлисти та спільний плейлист групи"),
        ("add", "Додати трек до плейлиста групи (відповіддю на аудіо)"),
        ("suggest", "Що послухати: добірка для тебе"),
        ("achievements", "Мої досягнення"),
        ("quiz", "Музична вікторина"),
        ("quizsettings", "Налаштування вікторини"),
        ("quiztop", "Рейтинг вікторини"),
        ("duel", "Дуель з другом"),
        ("recap", "Підсумки тижня і місяця"),
        ("cancel", "Скасувати дію"),
    ],
}
