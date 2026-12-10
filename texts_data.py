"""Translation catalogue data (ru/en/uk)."""

_T = {
    # --- кнопки и статусы загрузки ---
    'btn_cancel_dl': ("✖️ Отмена", "✖️ Cancel", "✖️ Скасувати"),
    'dl_cancelled': ("Загрузка отменена.", "Download cancelled.", "Завантаження скасовано."),
    'dl_eta': ("Примерное ожидание: {sec} сек", "Approx. wait: {sec} sec", "Орієнтовне очікування: {sec} сек"),
    'inline_loading_btn': ("⏳ Загрузка…", "⏳ Loading…", "⏳ Завантаження…"),
    'p_stats_card': ('\U0001f4ca \u041e\u0431\u043d\u043e\u0432\u0438\u0442\u044c \u043a\u0430\u0440\u0442\u043e\u0447\u043a\u0443', '\U0001f4ca Refresh card', '\U0001f4ca \u041e\u043d\u043e\u0432\u0438\u0442\u0438 \u043a\u0430\u0440\u0442\u043a\u0443'),
    'p_card_theme': ('\U0001f3a8 \u0422\u0435\u043c\u0430', '\U0001f3a8 Style', '\U0001f3a8 \u0422\u0435\u043c\u0430'),
    # --- главное меню ---
    'm_search': ("🎵 Найти музыку", "🎵 Find music", "🎵 Знайти музику"),
    'm_shazam': ("🎤 Узнать песню", "🎤 Identify a song", "🎤 Впізнати пісню"),
    'm_edit': ("✏️ Редактор треков", "✏️ Track editor", "✏️ Редактор треків"),
    'm_playlists': ("🎼 Плейлисты", "🎼 Playlists", "🎼 Плейлисти"),
    'm_suggest': ("💡 Что послушать", "💡 What to listen to", "💡 Що послухати"),
    'm_profile': ("👤 Профиль", "👤 Profile", "👤 Профіль"),
    'm_top': ("🔥 Популярное", "🔥 Popular", "🔥 Популярне"),
    'm_help': ("❓ Помощь", "❓ Help", "❓ Допомога"),
    'm_more': ('\u22ef \u0415\u0449\u0451', '\u22ef More', '\u22ef \u0429\u0435'),
    'm_menu': ('\u21a9 \u0413\u043b\u0430\u0432\u043d\u043e\u0435 \u043c\u0435\u043d\u044e', '\u21a9 Main menu', '\u21a9 \u0413\u043e\u043b\u043e\u0432\u043d\u0435 \u043c\u0435\u043d\u044e'),
    'm_placeholder': ("Название трека, ссылка или голосовое…", "Track name, link or voice message…",
                      "Назва треку, посилання або голосове…"),

    # --- приветствие и помощь ---
    'welcome': (
        "🎶 <b>Привет, {name}!</b>\nЯ найду и пришлю любую песню.\n\n"
        "<b>С чего начать</b>\n"
        "🔎 Напиши название или «автор + название»\n"
        "🔗 Или пришли ссылку YouTube / SoundCloud\n"
        "🎤 Или отправь голосовое с музыкой: узнаю, что играет\n\n"
        "<b>Ещё я умею</b>\n"
        "📜 Тексты песен · ℹ️ рассказы об исполнителях\n"
        "🎼 Плейлисты · ❤️ избранное · 🔔 новинки\n"
        "💡 Подборки · 🎮 викторина · 🏆 достижения\n"
        "⚡ Работаю в любом чате: набери {bot} и название\n\n"
        "👇 Остальное — в меню внизу\n<i>Версия {version}</i>",
        "🎶 <b>Hi, {name}!</b>\nI'll find and send you any song.\n\n"
        "<b>How to start</b>\n"
        "🔎 Type a name or «artist + title»\n"
        "🔗 Or send a YouTube / SoundCloud link\n"
        "🎤 Or send a voice message with music: I'll tell you what's playing\n\n"
        "<b>What else I can do</b>\n"
        "📜 Lyrics · ℹ️ artist info\n"
        "🎼 Playlists · ❤️ favorites · 🔔 new releases\n"
        "💡 Picks for you · 🎮 quiz · 🏆 achievements\n"
        "⚡ Works in any chat: type {bot} and a song name\n\n"
        "👇 Everything else is in the menu below\n<i>Version {version}</i>",
        "🎶 <b>Привіт, {name}!</b>\nЯ знайду і надішлю будь-яку пісню.\n\n"
        "<b>З чого почати</b>\n"
        "🔎 Напиши назву або «автор + назва»\n"
        "🔗 Або надішли посилання YouTube / SoundCloud\n"
        "🎤 Або надішли голосове з музикою: впізнаю, що грає\n\n"
        "<b>Ще я вмію</b>\n"
        "📜 Тексти пісень · ℹ️ розповіді про виконавців\n"
        "🎼 Плейлисти · ❤️ обране · 🔔 новинки\n"
        "💡 Добірки · 🎮 вікторина · 🏆 досягнення\n"
        "⚡ Працюю в будь-якому чаті: набери {bot} і назву\n\n"
        "👇 Решта — у меню внизу\n<i>Версія {version}</i>"),
    'help': (
        "💡 <b>Как мной пользоваться</b>\n\n"
        "<b>🎧 Музыка</b>\n"
        "🔎 Напиши название или «автор + название»\n"
        "🔗 Пришли ссылку YouTube или SoundCloud\n"
        "🎤 Отправь голосовое или аудио с музыкой: узнаю песню\n"
        "📃 Ссылка на плейлист YouTube или SoundCloud: скачаю по частям\n\n"
        "<b>🎛 Под каждым треком</b>\n"
        "❤️ В избранное · ➕ В плейлист\n"
        "📜 Текст песни · ℹ️ Об исполнителе (там же 🔔 «Следить за новинками»)\n"
        "✏️ Название, автор, обложка. Свой mp3 можно править в «Редакторе треков»\n\n"
        "<b>🎼 Коллекция</b>\n"
        "Плейлисты, избранное, история, достижения и язык (/lang): в «Профиле». "
        "У каждого трека в плейлисте есть кнопка «отправить другу» 📨\n\n"
        "<b>🎮 Ещё</b>\n"
        "💡 «Что послушать»: подборка по твоим поискам\n"
        "🎮 «Викторина» или /quiz: угадай песню по отрывку\n"
        "⚔️ /duel: вызови друга на музыкальную дуэль\n"
        "📊 /recap: итоги недели и месяца\n"
        "⚡ В любом чате: набери {bot} и название\n\n"
        "<b>👥 В группах</b>\n"
        "/song название: найти трек\n/artist имя: об исполнителе\n"
        "/playlist: общий плейлист группы\n/add: ответом на аудио, чтобы добавить его в общий плейлист\n"
        "/quiz: викторина, /quizsettings: её настройки, /quizevery 3: частота в часах (для админов)\n\n"
        "✖️ /cancel отменяет текущее действие.",
        "💡 <b>How to use me</b>\n\n"
        "<b>🎧 Music</b>\n"
        "🔎 Type a name or «artist + title»\n"
        "🔗 Send a YouTube or SoundCloud link\n"
        "🎤 Send a voice message or audio with music: I'll identify the song\n"
        "📃 Send a YouTube or SoundCloud playlist link: I'll download it in parts\n\n"
        "<b>🎛 Under every track</b>\n"
        "❤️ Favorite · ➕ Add to playlist\n"
        "📜 Lyrics · ℹ️ About the artist (also 🔔 «Follow new releases»)\n"
        "✏️ Title, artist, cover. Your own mp3 can be edited in «Track editor»\n\n"
        "<b>🎼 Your collection</b>\n"
        "Playlists, favorites, history, achievements and language (/lang): in «Profile». "
        "Every track in a playlist has a «send to a friend» button 📨\n\n"
        "<b>🎮 More</b>\n"
        "💡 «What to listen to»: picks based on your searches\n"
        "🎮 «Quiz» or /quiz: guess a song from a clip\n"
        "⚔️ /duel: challenge a friend to a music duel\n"
        "📊 /recap: your week and month in music\n"
        "⚡ In any chat: type {bot} and a song name\n\n"
        "<b>👥 In groups</b>\n"
        "/song name: find a track\n/artist name: artist info\n"
        "/playlist: the group's shared playlist\n/add: reply to an audio to add it to the shared playlist\n"
        "/quiz: a quiz round, /quizsettings: its settings, /quizevery 3: frequency in hours (admins)\n\n"
        "✖️ /cancel cancels the current action.",
        "💡 <b>Як мною користуватися</b>\n\n"
        "<b>🎧 Музика</b>\n"
        "🔎 Напиши назву або «автор + назва»\n"
        "🔗 Надішли посилання YouTube або SoundCloud\n"
        "🎤 Надішли голосове або аудіо з музикою: впізнаю пісню\n"
        "📃 Посилання на плейлист YouTube або SoundCloud: завантажу частинами\n\n"
        "<b>🎛 Під кожним треком</b>\n"
        "❤️ В обране · ➕ До плейлиста\n"
        "📜 Текст пісні · ℹ️ Про виконавця (там же 🔔 «Стежити за новинками»)\n"
        "✏️ Назва, автор, обкладинка. Свій mp3 можна правити в «Редакторі треків»\n\n"
        "<b>🎼 Колекція</b>\n"
        "Плейлисти, обране, історія, досягнення та мова (/lang): у «Профілі». "
        "У плейлисті біля кожного треку є кнопка «надіслати другу» 📨\n\n"
        "<b>🎮 Ще</b>\n"
        "💡 «Що послухати»: добірка за твоїми пошуками\n"
        "🎮 «Вікторина» або /quiz: вгадай пісню за уривком\n"
        "⚔️ /duel: клич друга на музичну дуель\n"
        "📊 /recap: підсумки тижня і місяця\n"
        "⚡ У будь-якому чаті: набери {bot} і назву\n\n"
        "<b>👥 У групах</b>\n"
        "/song назва: знайти трек\n/artist ім'я: про виконавця\n"
        "/playlist: спільний плейлист групи\n/add: відповіддю на аудіо, щоб додати його до спільного плейлиста\n"
        "/quiz: вікторина, /quizsettings: її налаштування, /quizevery 3: частота в годинах (для адмінів)\n\n"
        "✖️ /cancel скасовує поточну дію."),

    # --- общие сообщения ---
    'not_found': ("😕 <b>Ничего не нашёл.</b>\nПопробуй изменить запрос или написать «автор + название».",
                  "😕 <b>Nothing found.</b>\nTry changing the query or type «artist + title».",
                  "😕 <b>Нічого не знайшов.</b>\nСпробуй змінити запит або написати «автор + назва»."),
    'search_error': ("⚠️ <b>Поиск сейчас не отвечает.</b>\nПопробуй ещё раз через минуту.",
                     "⚠️ <b>Search is not responding.</b>\nTry again in a minute.",
                     "⚠️ <b>Пошук зараз не відповідає.</b>\nСпробуй ще раз за хвилину."),
    'expired_search': ("⌛ Список устарел. Отправь запрос ещё раз.",
                       "⌛ This list has expired. Send your request again.",
                       "⌛ Список застарів. Надішли запит ще раз."),
    'expired_track': ("⌛ Данные трека устарели. Скачай его заново.",
                      "⌛ Track data has expired. Download it again.",
                      "⌛ Дані треку застаріли. Завантаж його знову."),
    'busy': ("⏳ Я ещё скачиваю твой предыдущий трек. Дождись его.",
             "⏳ I'm still downloading your previous track. Please wait.",
             "⏳ Я ще завантажую твій попередній трек. Зачекай."),
    'flood': ("🐢 Не так быстро! Подожди пару секунд.",
              "🐢 Not so fast! Wait a couple of seconds.",
              "🐢 Не так швидко! Зачекай пару секунд."),
    'dl_failed': ("😔 <b>Не получилось скачать этот трек.</b>\nВыбери другой вариант из списка или попробуй чуть позже.",
                  "😔 <b>Couldn't download this track.</b>\nPick another option from the list or try again later.",
                  "😔 <b>Не вдалося завантажити цей трек.</b>\nОбери інший варіант зі списку або спробуй трохи пізніше."),
    'too_long': ("⏱ Трек длиннее {mins} минут. Такие я не качаю.",
                 "⏱ The track is longer than {mins} minutes. I don't download those.",
                 "⏱ Трек довший за {mins} хвилин. Такі я не завантажую."),
    'cancelled': ("✖️ Отменено. Можешь отправить новый запрос.",
                  "✖️ Cancelled. You can send a new request.",
                  "✖️ Скасовано. Можеш надіслати новий запит."),

    # --- поиск и скачивание ---
    'searching': ("🔎 Ищу <b>{q}</b>…", "🔎 Searching <b>{q}</b>…", "🔎 Шукаю <b>{q}</b>…"),
    'found_hdr': ("🎧 <b>Вот что нашлось</b> по запросу «{q}»", "🎧 <b>Here's what I found</b> for “{q}”",
                  "🎧 <b>Ось що знайшлося</b> за запитом «{q}»"),
    'tap_number': ("👇 Нажми на номер, чтобы скачать", "👇 Tap a number to download", "👇 Натисни на номер, щоб завантажити"),
    'close': ("✖️ Закрыть", "✖️ Close", "✖️ Закрити"),
    'b_dl_n': ("⬇️ {n}", "⬇️ {n}", "⬇️ {n}"),
    'f_all': ("Все", "All", "Усі"),
    'f_short': ("До 5 мин", "Up to 5m", "До 5 хв"),
    'f_original': ("Оригинал", "Original", "Оригінал"),
    'sr_suggested': ("Рекомендуем: ", "Suggested: ", "Рекомендуємо: "),
    'sr_no_match': ("Под этот фильтр ничего не нашлось. Попробуй «Все».", "No results match this filter. Try «All».",
                    "За цим фільтром нічого не знайшлося. Спробуй «Усі»."),
    'dl_cancelling': ("Отменяю…", "Cancelling…", "Скасовую…"),
    'dl_no_active': ("Сейчас ничего не скачивается", "No active download", "Зараз нічого не завантажується"),
    'card_unknown': ("Неизвестный стиль карточки", "Unknown card style", "Невідомий стиль картки"),
    'lyr_trimmed': ("(текст обрезан)", "(lyrics truncated)", "(текст обрізано)"),
    'qz_theme_usage': ("Формат: /quiztheme mix, ru, ua или world", "Usage: /quiztheme mix, ru, ua or world",
                       "Формат: /quiztheme mix, ru, ua або world"),
    'qz_theme_set': ("🎮 Тема викторины: {theme}", "🎮 Quiz theme: {theme}", "🎮 Тема вікторини: {theme}"),
    'qz_you_mark': (" ← ты", " ← you", " ← ти"),
    # --- инлайн-режим ---
    'in_loading': ("⏳ <b>Загрузка…</b>\n🎵 <b>{performer} — {title}</b>", "⏳ <b>Loading…</b>\n🎵 <b>{performer} — {title}</b>",
                   "⏳ <b>Завантаження…</b>\n🎵 <b>{performer} — {title}</b>"),
    'in_desc': ("⏱ {dur} · нажми, чтобы отправить в чат", "⏱ {dur} · tap to send to the chat", "⏱ {dur} · натисни, щоб надіслати в чат"),
    'in_none_title': ("😕 Ничего не нашёл", "😕 Nothing found", "😕 Нічого не знайшов"),
    'in_none_desc': ("Попробуй изменить запрос", "Try changing the query", "Спробуй змінити запит"),
    'in_none_msg': ("😕 По запросу «{q}» ничего не нашлось.", "😕 Nothing found for “{q}”.", "😕 За запитом «{q}» нічого не знайшлося."),
    'in_expired': ("⌛ Результат устарел. Начни поиск заново.", "⌛ This result has expired. Start the search again.",
                   "⌛ Результат застарів. Почни пошук заново."),
    'reading_link': ("🔗 <b>Читаю ссылку…</b>", "🔗 <b>Reading the link…</b>", "🔗 <b>Читаю посилання…</b>"),
    'in_cache': ("⚡ <b>Нашёл в кэше!</b>\n{header}\n\n📤 Отправляю…", "⚡ <b>Found in cache!</b>\n{header}\n\n📤 Sending…",
                 "⚡ <b>Знайшов у кеші!</b>\n{header}\n\n📤 Надсилаю…"),
    'queued': ("⏳ <b>Ты в очереди</b>\n{header}\n\nСкоро начну…", "⏳ <b>You're in the queue</b>\n{header}\n\nStarting soon…",
               "⏳ <b>Ти в черзі</b>\n{header}\n\nСкоро почну…"),
    'downloading': ("⬇️ <b>Скачиваю…</b>\n{header}\n\n{bar} {pct}%", "⬇️ <b>Downloading…</b>\n{header}\n\n{bar} {pct}%",
                    "⬇️ <b>Завантажую…</b>\n{header}\n\n{bar} {pct}%"),
    'processing': ("🎛 <b>Обрабатываю звук…</b>\n{header}\n\n{bar} 100%", "🎛 <b>Processing audio…</b>\n{header}\n\n{bar} 100%",
                   "🎛 <b>Обробляю звук…</b>\n{header}\n\n{bar} 100%"),
    'sending': ("📤 <b>Отправляю…</b>\n{header}", "📤 <b>Sending…</b>\n{header}", "📤 <b>Надсилаю…</b>\n{header}"),
    'too_big': ("📦 Файл получился слишком большим ({mb} МБ). Выбери другой вариант.",
                "📦 The file is too large ({mb} MB). Pick another option.",
                "📦 Файл вийшов завеликим ({mb} МБ). Обери інший варіант."),
    'link_bad': ("🔗 Я принимаю ссылки только на YouTube и SoundCloud.", "🔗 I only accept YouTube and SoundCloud links.",
                 "🔗 Я приймаю посилання лише на YouTube і SoundCloud."),
    'link_unreadable': ("😕 Не смог прочитать ссылку. Проверь её или напиши название трека.",
                        "😕 Couldn't read the link. Check it or type the track name.",
                        "😕 Не зміг прочитати посилання. Перевір його або напиши назву треку."),
    'link_live': ("📡 Прямые эфиры я не скачиваю.", "📡 I don't download live streams.", "📡 Прямі ефіри я не завантажую."),

    # --- кнопки под треком ---
    'b_title': ("✏️ Название", "✏️ Title", "✏️ Назва"),
    'b_artist': ("👤 Автор", "👤 Artist", "👤 Автор"),
    'b_cover': ("🖼 Обложка", "🖼 Cover", "🖼 Обкладинка"),
    'b_lyrics': ("📜 Текст песни", "📜 Lyrics", "📜 Текст пісні"),
    'b_fav': ("❤️ В избранное", "❤️ Favorite", "❤️ В обране"),
    'b_back': ("⬅️ Назад к поиску", "⬅️ Back to search", "⬅️ Назад до пошуку"),
    'b_playlist': ("➕ В плейлист", "➕ Add to playlist", "➕ До плейлиста"),
    'b_group_playlist': ("👥 В плейлист группы", "👥 Add to group playlist", "👥 До плейлиста групи"),
    'b_about': ("ℹ️ Об исполнителе", "ℹ️ About the artist", "ℹ️ Про виконавця"),
    'fav_added': ("❤️ Добавил в избранное!", "❤️ Added to favorites!", "❤️ Додав в обране!"),
    'fav_exists': ("💛 Этот трек уже в избранном.", "💛 This track is already in favorites.", "💛 Цей трек уже в обраному."),
    'lyr_none': ("🤷 Текст для этой песни не найден. Попробуй поправить название или автора.",
                 "🤷 Lyrics for this song weren't found. Try fixing the title or artist.",
                 "🤷 Текст для цієї пісні не знайдено. Спробуй виправити назву або автора."),
    'lyr_down': ("⚠️ Сервисы текстов сейчас не отвечают. Попробуй позже.",
                 "⚠️ Lyrics services aren't responding. Try again later.",
                 "⚠️ Сервіси текстів зараз не відповідають. Спробуй пізніше."),

    # --- профиль ---
    'profile': ("👤 <b>Твой профиль</b>\n<i>ID <code>{uid}</code> · с нами с {since}</i>\n\n"
                "🎵 Скачано треков: <b>{tracks}</b>\n❤️ Избранное: <b>{favs}</b>\n🎼 Плейлисты: <b>{pls}</b>\n"
                "🏆 Достижения: <b>{ach}/{ach_total}</b>\n🔥 Серия дней: <b>{streak}</b>",
                "👤 <b>Your profile</b>\n<i>ID <code>{uid}</code> · with us since {since}</i>\n\n"
                "🎵 Tracks downloaded: <b>{tracks}</b>\n❤️ Favorites: <b>{favs}</b>\n🎼 Playlists: <b>{pls}</b>\n"
                "🏆 Achievements: <b>{ach}/{ach_total}</b>\n🔥 Day streak: <b>{streak}</b>",
                "👤 <b>Твій профіль</b>\n<i>ID <code>{uid}</code> · з нами з {since}</i>\n\n"
                "🎵 Завантажено треків: <b>{tracks}</b>\n❤️ Обране: <b>{favs}</b>\n🎼 Плейлисти: <b>{pls}</b>\n"
                "🏆 Досягнення: <b>{ach}/{ach_total}</b>\n🔥 Серія днів: <b>{streak}</b>"),
    'p_history': ("📜 История", "📜 History", "📜 Історія"),
    'p_favs': ("❤️ Избранное", "❤️ Favorites", "❤️ Обране"),
    'p_ach': ("🏆 Достижения", "🏆 Achievements", "🏆 Досягнення"),
    'p_subs': ("🔔 Новинки", "🔔 New releases", "🔔 Новинки"),
    'p_lang': ("🌐 Язык", "🌐 Language", "🌐 Мова"),
    'back': ("⬅️ Назад", "⬅️ Back", "⬅️ Назад"),
    'clear': ("🗑 Очистить", "🗑 Clear", "🗑 Очистити"),
    'history_title': ("📜 <b>Последние треки</b>", "📜 <b>Recent tracks</b>", "📜 <b>Останні треки</b>"),
    'empty': ("Пока пусто.", "Nothing here yet.", "Поки порожньо."),
    'favs_title': ("❤️ <b>Избранное</b>", "❤️ <b>Favorites</b>", "❤️ <b>Обране</b>"),
    'favs_empty': ("Пока пусто. Жми «❤️ В избранное» под треком.", "Nothing here yet. Tap «❤️ Favorite» under a track.",
                   "Поки порожньо. Натискай «❤️ В обране» під треком."),
    'favs_cleared': ("🗑 Избранное очищено.", "🗑 Favorites cleared.", "🗑 Обране очищено."),
    'top_title': ("🔥 <b>Популярное сейчас</b>", "🔥 <b>Popular right now</b>", "🔥 <b>Популярне зараз</b>"),
    'top_empty': ("📭 Пока нет данных. Скачай первый трек!", "📭 No data yet. Download your first track!",
                  "📭 Поки немає даних. Завантаж перший трек!"),
    'tip_search': ("🎶 Просто напиши название трека или «автор + название».", "🎶 Just type a track name or «artist + title».",
                   "🎶 Просто напиши назву треку або «автор + назва»."),
    'tip_shazam': ("🎤 Отправь голосовое сообщение или аудиофайл с играющей музыкой, и я узнаю трек.",
                   "🎤 Send a voice message or an audio file with music playing and I'll recognize the track.",
                   "🎤 Надішли голосове повідомлення або аудіофайл з музикою, і я впізнаю трек."),

    # --- редактор ---
    'edit_intro': ("✏️ <b>Редактор названий</b>\n\nОтправь мне аудиофайл (mp3 или m4a, до 20 МБ). Я верну его с кнопками, "
                   "где можно поменять <b>название</b>, <b>автора</b> и <b>обложку</b>.\n\n✖️ /cancel отменяет действие.",
                   "✏️ <b>Track editor</b>\n\nSend me an audio file (mp3 or m4a, up to 20 MB). I'll send it back with buttons "
                   "to change the <b>title</b>, <b>artist</b> and <b>cover</b>.\n\n✖️ /cancel cancels the action.",
                   "✏️ <b>Редактор назв</b>\n\nНадішли мені аудіофайл (mp3 або m4a, до 20 МБ). Я поверну його з кнопками, "
                   "де можна змінити <b>назву</b>, <b>автора</b> й <b>обкладинку</b>.\n\n✖️ /cancel скасовує дію."),
    'ed_title': ("✏️ Отправь новое название трека (или /cancel):", "✏️ Send the new track title (or /cancel):",
                 "✏️ Надішли нову назву треку (або /cancel):"),
    'ed_artist': ("👤 Отправь нового автора (или /cancel):", "👤 Send the new artist (or /cancel):",
                  "👤 Надішли нового автора (або /cancel):"),
    'ed_cover': ("🖼 Отправь новую фотографию для обложки (или /cancel):", "🖼 Send a new photo for the cover (or /cancel):",
                 "🖼 Надішли нове фото для обкладинки (або /cancel):"),
    'ed_updating': ("⏳ Обновляю трек…", "⏳ Updating the track…", "⏳ Оновлюю трек…"),
    'ed_done': ("✅ Готово! Трек обновлён.", "✅ Done! The track is updated.", "✅ Готово! Трек оновлено."),
    'ed_fail': ("😔 Не удалось обновить трек. Файлы больше 20 МБ изменить нельзя.",
                "😔 Couldn't update the track. Files over 20 MB can't be edited.",
                "😔 Не вдалося оновити трек. Файли понад 20 МБ змінити не можна."),
    'ed_wait_audio': ("📎 Жду от тебя аудиофайл. Отправь трек или нажми /cancel.",
                      "📎 Waiting for an audio file. Send a track or tap /cancel.",
                      "📎 Чекаю на аудіофайл. Надішли трек або натисни /cancel."),
    'ed_need_audio': ("📎 Для редактора нужен аудиофайл (mp3), а не голосовое. Отправь трек или /cancel.",
                      "📎 The editor needs an audio file (mp3), not a voice message. Send a track or /cancel.",
                      "📎 Для редактора потрібен аудіофайл (mp3), а не голосове. Надішли трек або /cancel."),
    'file_big': ("📦 Файл больше 20 МБ. Отправь фрагмент покороче (хватит 10–20 секунд).",
                 "📦 The file is over 20 MB. Send a shorter clip (10–20 seconds is enough).",
                 "📦 Файл більший за 20 МБ. Надішли коротший фрагмент (досить 10–20 секунд)."),

    # --- Shazam ---
    'sh_listening': ("🎧 <b>Слушаю…</b> Пытаюсь узнать, что играет.", "🎧 <b>Listening…</b> Trying to recognize what's playing.",
                     "🎧 <b>Слухаю…</b> Намагаюся впізнати, що грає."),
    'sh_found': ("✅ <b>Узнал!</b>\n🎵 {artist} — {title}\n\n🔎 Ищу, где скачать…",
                 "✅ <b>Got it!</b>\n🎵 {artist} — {title}\n\n🔎 Looking for a download…",
                 "✅ <b>Впізнав!</b>\n🎵 {artist} — {title}\n\n🔎 Шукаю, де завантажити…"),
    'sh_unavailable': ("⚙️ Распознавание сейчас недоступно. Напиши название трека текстом.",
                       "⚙️ Recognition is unavailable right now. Type the track name instead.",
                       "⚙️ Розпізнавання зараз недоступне. Напиши назву треку текстом."),
    'sh_not_found': ("🤔 <b>Не смог узнать трек.</b>\nПопробуй запись подольше (10–20 секунд) и без лишних шумов.",
                     "🤔 <b>Couldn't recognize the track.</b>\nTry a longer recording (10–20 seconds) without background noise.",
                     "🤔 <b>Не зміг впізнати трек.</b>\nСпробуй довший запис (10–20 секунд) без зайвих шумів."),
    'sh_error': ("⚠️ Не получилось распознать. Попробуй ещё раз.", "⚠️ Recognition failed. Try again.",
                 "⚠️ Не вдалося розпізнати. Спробуй ще раз."),
    'file_error': ("⚠️ Не получилось обработать файл. Попробуй ещё раз.", "⚠️ Couldn't process the file. Try again.",
                   "⚠️ Не вдалося обробити файл. Спробуй ще раз."),

    # --- плейлисты ---
    'pl_title': ("🎼 <b>Твои плейлисты</b>", "🎼 <b>Your playlists</b>", "🎼 <b>Твої плейлисти</b>"),
    'pl_empty': ("У тебя пока нет плейлистов. Создай первый или нажми «➕ В плейлист» под любым треком.",
                 "You have no playlists yet. Create one or tap «➕ Add to playlist» under any track.",
                 "У тебе поки немає плейлистів. Створи перший або натисни «➕ До плейлиста» під будь-яким треком."),
    'pl_new': ("➕ Создать плейлист", "➕ New playlist", "➕ Створити плейлист"),
    'pl_ask_name': ("✏️ Напиши название нового плейлиста (до 40 символов) или /cancel.",
                    "✏️ Send a name for the new playlist (up to 40 characters) or /cancel.",
                    "✏️ Напиши назву нового плейлиста (до 40 символів) або /cancel."),
    'pl_created': ("✅ Плейлист «{name}» создан.", "✅ Playlist “{name}” created.", "✅ Плейлист «{name}» створено."),
    'pl_added': ("✅ Добавил в плейлист «{name}».", "✅ Added to playlist “{name}”.", "✅ Додав до плейлиста «{name}»."),
    'pl_dup': ("💛 Этот трек уже в плейлисте «{name}».", "💛 This track is already in “{name}”.",
               "💛 Цей трек уже в плейлисті «{name}»."),
    'pl_full': ("📦 В плейлисте уже {n} треков, это максимум.", "📦 The playlist already has {n} tracks, that's the maximum.",
                "📦 У плейлисті вже {n} треків, це максимум."),
    'pl_limit': ("📚 Максимум {n} плейлистов. Удали ненужный.", "📚 Up to {n} playlists. Delete one you don't need.",
                 "📚 Максимум {n} плейлистів. Видали непотрібний."),
    'pl_view_hdr': ("🎼 <b>{name}</b>\nТреков: {n}", "🎼 <b>{name}</b>\nTracks: {n}", "🎼 <b>{name}</b>\nТреків: {n}"),
    'pl_view_empty': ("Пока пусто. Добавляй треки кнопкой «➕ В плейлист» под треком.",
                      "Nothing here yet. Add tracks with «➕ Add to playlist» under a track.",
                      "Поки порожньо. Додавай треки кнопкою «➕ До плейлиста» під треком."),
    'pl_send_all': ("📤 Отправить все (до 10)", "📤 Send all (up to 10)", "📤 Надіслати всі (до 10)"),
    'pl_delete': ("🗑 Удалить плейлист", "🗑 Delete playlist", "🗑 Видалити плейлист"),
    'pl_delete_ask': ("Удалить плейлист «{name}»? Это нельзя отменить.", "Delete the playlist “{name}”? This can't be undone.",
                      "Видалити плейлист «{name}»? Це не можна скасувати."),
    'pl_deleted': ("🗑 Плейлист удалён.", "🗑 Playlist deleted.", "🗑 Плейлист видалено."),
    'pl_yes': ("✅ Да, удалить", "✅ Yes, delete", "✅ Так, видалити"),
    'pl_no': ("↩️ Отмена", "↩️ Cancel", "↩️ Скасувати"),
    'pl_to_list': ("⬅️ К плейлистам", "⬅️ To playlists", "⬅️ До плейлистів"),
    'pl_pick': ("Выбери плейлист для трека:", "Choose a playlist for the track:", "Обери плейлист для треку:"),
    'pl_default_name': ("Мой плейлист", "My playlist", "Мій плейлист"),
    'pl_not_yours': ("🔒 Это не твой плейлист.", "🔒 This isn't your playlist.", "🔒 Це не твій плейлист."),
    'pl_gone': ("😕 Плейлист не найден.", "😕 Playlist not found.", "😕 Плейлист не знайдено."),
    'pl_removed': ("❌ Убрал из плейлиста.", "❌ Removed from the playlist.", "❌ Прибрав з плейлиста."),
    'pl_no_rights': ("🔒 Убрать трек может тот, кто его добавил, или админ группы.",
                     "🔒 Only the person who added the track or a group admin can remove it.",
                     "🔒 Прибрати трек може той, хто його додав, або адмін групи."),
    'gpl_name': ("Общий плейлист", "Shared playlist", "Спільний плейлист"),
    'gpl_title': ("👥 <b>Общий плейлист группы</b>\nТреков: {n}", "👥 <b>Group shared playlist</b>\nTracks: {n}",
                  "👥 <b>Спільний плейлист групи</b>\nТреків: {n}"),
    'gpl_only_group': ("👥 Эта команда работает в группах.", "👥 This command works in groups.",
                       "👥 Ця команда працює в групах."),
    'gpl_add_hint': ("↩️ Ответь командой /add на сообщение с аудио, чтобы добавить его в общий плейлист.",
                     "↩️ Reply to an audio message with /add to put it in the shared playlist.",
                     "↩️ Дай відповідь командою /add на повідомлення з аудіо, щоб додати його до спільного плейлиста."),
    'gpl_empty': ("Пока пусто. Добавляй треки кнопкой «👥 В плейлист группы» или командой /add.",
                  "Nothing here yet. Add tracks with «👥 Add to group playlist» or /add.",
                  "Поки порожньо. Додавай треки кнопкою «👥 До плейлиста групи» або командою /add."),

    # --- исполнитель, подписки, новинки ---
    'ar_not_found': ("🤷 Не нашёл информацию об этом исполнителе.", "🤷 Couldn't find info about this artist.",
                     "🤷 Не знайшов інформації про цього виконавця."),
    'ar_unavailable': ("⚠️ Сервис с информацией об исполнителях не отвечает. Попробуй позже.",
                       "⚠️ The artist info service isn't responding. Try again later.",
                       "⚠️ Сервіс з інформацією про виконавців не відповідає. Спробуй пізніше."),
    'ar_usage': ("👤 Напиши имя исполнителя: <code>/artist Имя</code>", "👤 Send an artist name: <code>/artist Name</code>",
                 "👤 Напиши ім'я виконавця: <code>/artist Ім'я</code>"),
    'ar_card': ("👤 <b>{name}</b>\n👥 Фанатов: <b>{fans}</b>\n💿 Альбомов: <b>{albums}</b>\n\n🔥 <b>Популярные треки:</b>\n{tracks}\n\n"
                "👇 Нажми на номер, чтобы найти трек",
                "👤 <b>{name}</b>\n👥 Fans: <b>{fans}</b>\n💿 Albums: <b>{albums}</b>\n\n🔥 <b>Popular tracks:</b>\n{tracks}\n\n"
                "👇 Tap a number to find the track",
                "👤 <b>{name}</b>\n👥 Фанатів: <b>{fans}</b>\n💿 Альбомів: <b>{albums}</b>\n\n🔥 <b>Популярні треки:</b>\n{tracks}\n\n"
                "👇 Натисни на номер, щоб знайти трек"),
    'ar_sub': ("🔔 Следить за новинками", "🔔 Follow new releases", "🔔 Стежити за новинками"),
    'ar_unsub': ("🔕 Не следить", "🔕 Unfollow", "🔕 Не стежити"),
    'ar_subscribed': ("🔔 Готово! Напишу, когда у {name} выйдет новинка.", "🔔 Done! I'll message you when {name} releases something new.",
                      "🔔 Готово! Напишу, коли в {name} вийде новинка."),
    'ar_unsubscribed': ("🔕 Больше не слежу за {name}.", "🔕 No longer following {name}.", "🔕 Більше не стежу за {name}."),
    'sub_title': ("🔔 <b>Новинки: твои подписки</b>\nНажми на имя, чтобы отписаться.",
                  "🔔 <b>New releases: your subscriptions</b>\nTap a name to unfollow.",
                  "🔔 <b>Новинки: твої підписки</b>\nНатисни на ім'я, щоб відписатися."),
    'sub_empty': ("🔔 Подписок пока нет. Открой «ℹ️ Об исполнителе» под треком и нажми «🔔 Следить за новинками».",
                  "🔔 No subscriptions yet. Open «ℹ️ About the artist» under a track and tap «🔔 Follow new releases».",
                  "🔔 Підписок поки немає. Відкрий «ℹ️ Про виконавця» під треком і натисни «🔔 Стежити за новинками»."),
    'rel_msg': ("🆕 <b>Новинка!</b>\n👤 {artist}\n💿 {title}\n📅 {date}\n\n{tracks}\n\n👇 Нажми на номер, чтобы найти трек",
                "🆕 <b>New release!</b>\n👤 {artist}\n💿 {title}\n📅 {date}\n\n{tracks}\n\n👇 Tap a number to find the track",
                "🆕 <b>Новинка!</b>\n👤 {artist}\n💿 {title}\n📅 {date}\n\n{tracks}\n\n👇 Натисни на номер, щоб знайти трек"),

    # --- предложения ---
    'sg_title': ("💡 <b>Что послушать</b>\nПодборка по твоим прошлым поискам:\n\n{items}\n\n👇 Нажми на номер, чтобы найти трек",
                 "💡 <b>What to listen to</b>\nPicks based on your past searches:\n\n{items}\n\n👇 Tap a number to find the track",
                 "💡 <b>Що послухати</b>\nДобірка за твоїми минулими пошуками:\n\n{items}\n\n👇 Натисни на номер, щоб знайти трек"),
    'sg_popular': ("💡 <b>Что послушать</b>\nПока мало данных о твоих вкусах, вот популярное:\n\n{items}\n\n👇 Нажми на номер, чтобы найти трек",
                   "💡 <b>What to listen to</b>\nNot enough data about your taste yet, here's what's popular:\n\n{items}\n\n👇 Tap a number to find the track",
                   "💡 <b>Що послухати</b>\nПоки мало даних про твої смаки, ось популярне:\n\n{items}\n\n👇 Натисни на номер, щоб знайти трек"),
    'sg_refresh': ("🔄 Обновить", "🔄 Refresh", "🔄 Оновити"),
    'sg_wait': ("💡 Подбираю для тебя…", "💡 Picking something for you…", "💡 Добираю для тебе…"),
    'sg_fail': ("😕 Пока нечего предложить. Поищи пару треков, и я подберу рекомендации.",
                "😕 Nothing to suggest yet. Search for a few tracks and I'll pick recommendations.",
                "😕 Поки нічого запропонувати. Пошукай кілька треків, і я підберу рекомендації."),

    # --- достижения ---
    'ach_title': ("🏆 <b>Достижения</b> ({done}/{total})\n🔥 Серия дней: <b>{streak}</b> (рекорд {best})\n",
                  "🏆 <b>Achievements</b> ({done}/{total})\n🔥 Day streak: <b>{streak}</b> (best {best})\n",
                  "🏆 <b>Досягнення</b> ({done}/{total})\n🔥 Серія днів: <b>{streak}</b> (рекорд {best})\n"),
    'ach_new': ("🏆 <b>Новое достижение!</b>\n{items}", "🏆 <b>New achievement!</b>\n{items}", "🏆 <b>Нове досягнення!</b>\n{items}"),
    'd_tracks': ("скачать треков: {n}", "download tracks: {n}", "завантажити треків: {n}"),
    'd_streak': ("слушать {n} дн. подряд", "listen {n} days in a row", "слухати {n} дн. поспіль"),
    'd_artists': ("разных исполнителей: {n}", "different artists: {n}", "різних виконавців: {n}"),
    'd_playlists': ("создать плейлистов: {n}", "create playlists: {n}", "створити плейлистів: {n}"),
    'd_pltracks': ("треков в одном плейлисте: {n}", "tracks in one playlist: {n}", "треків в одному плейлисті: {n}"),
    'd_shazam': ("узнать песен через Shazam: {n}", "recognize songs with Shazam: {n}", "впізнати пісень через Shazam: {n}"),
    'd_lyrics': ("открыть текстов песен: {n}", "open song lyrics: {n}", "відкрити текстів пісень: {n}"),
    'd_edits': ("изменить треков в редакторе: {n}", "edit tracks in the editor: {n}", "змінити треків у редакторі: {n}"),
    'd_night': ("скачать трек ночью (00:00–05:00)", "download a track at night (00:00–05:00)", "завантажити трек уночі (00:00–05:00)"),
    'a_first': ("Первый трек", "First track", "Перший трек"),
    'a_t10': ("Разогрев", "Warm-up", "Розігрів"),
    'a_t50': ("Меломан", "Music lover", "Меломан"),
    'a_t100': ("Сотка", "Hundred club", "Сотня"),
    'a_t500': ("Легенда", "Legend", "Легенда"),
    'a_streak3': ("Три дня подряд", "Three days in a row", "Три дні поспіль"),
    'a_streak7': ("Неделя с музыкой", "A week of music", "Тиждень з музикою"),
    'a_streak30': ("Месяц с музыкой", "A month of music", "Місяць з музикою"),
    'a_artists10': ("Исследователь", "Explorer", "Дослідник"),
    'a_artists30': ("Коллекционер исполнителей", "Artist collector", "Колекціонер виконавців"),
    'a_pl1': ("Первый плейлист", "First playlist", "Перший плейлист"),
    'a_pltracks20': ("Коллекционер", "Collector", "Колекціонер"),
    'a_shazam5': ("Музыкальный детектив", "Music detective", "Музичний детектив"),
    'a_lyrics10': ("Любитель текстов", "Lyrics fan", "Любитель текстів"),
    'a_edits3': ("Редактор", "Editor", "Редактор"),
    'a_night': ("Ночная сова", "Night owl", "Нічна сова"),

    # --- язык ---
    'lang_title': ("🌐 <b>Выбери язык</b>", "🌐 <b>Choose a language</b>", "🌐 <b>Обери мову</b>"),
    'lang_set': ("✅ Язык: Русский", "✅ Language: English", "✅ Мова: Українська"),
    'song_usage': ("🎶 Напиши название после команды:\n<code>/song Название песни</code>",
                   "🎶 Add a song name after the command:\n<code>/song Song name</code>",
                   "🎶 Напиши назву після команди:\n<code>/song Назва пісні</code>"),
    'edit_big': ("📦 Файл больше 20 МБ: Telegram не даёт боту скачивать такие файлы, а для смены названия это нужно. Отправь файл поменьше.",
                 "📦 The file is over 20 MB: Telegram doesn't let bots download such files, and that's needed to change the title. Send a smaller file.",
                 "📦 Файл більший за 20 МБ: Telegram не дозволяє ботам завантажувати такі файли, а для зміни назви це потрібно. Надішли менший файл."),
    'edit_accepting': ("⏳ Принимаю трек…", "⏳ Receiving the track…", "⏳ Приймаю трек…"),
    'edit_got': ("✅ <b>Трек получил!</b>\n🎵 {performer} — {title}\n\nЖми кнопки под треком: ✏️ Название, 👤 Автор или 🖼 Обложка.",
                 "✅ <b>Got the track!</b>\n🎵 {performer} — {title}\n\nUse the buttons under the track: ✏️ Title, 👤 Artist or 🖼 Cover.",
                 "✅ <b>Трек отримав!</b>\n🎵 {performer} — {title}\n\nНатискай кнопки під треком: ✏️ Назва, 👤 Автор або 🖼 Обкладинка."),
    'edit_intake_fail': ("😔 Не получилось принять файл. Попробуй ещё раз или отправь другой.",
                         "😔 Couldn't accept the file. Try again or send another one.",
                         "😔 Не вдалося прийняти файл. Спробуй ще раз або надішли інший."),
    'ed_cover_wait': ("⏳ Меняю обложку…", "⏳ Changing the cover…", "⏳ Змінюю обкладинку…"),
    'ed_cover_done': ("✅ Готово! Обложка обновлена.", "✅ Done! The cover is updated.", "✅ Готово! Обкладинку оновлено."),
    'ed_cover_fail': ("😔 Не удалось поменять обложку. Файлы больше 20 МБ изменить нельзя.",
                      "😔 Couldn't change the cover. Files over 20 MB can't be edited.",
                      "😔 Не вдалося змінити обкладинку. Файли понад 20 МБ змінити не можна."),
    'doc_bad': ("📎 Поддерживаются mp3 и m4a. Отправь подходящий файл или нажми /cancel.",
                "📎 Only mp3 and m4a are supported. Send a suitable file or tap /cancel.",
                "📎 Підтримуються mp3 і m4a. Надішли підходящий файл або натисни /cancel."),
    'friend': ("друг", "friend", "друже"),
    # --- меню и достижения за викторину ---
    'm_quiz': ("🎮 Викторина", "🎮 Quiz", "🎮 Вікторина"),
    'a_quiz5': ("Знаток", "Connoisseur", "Знавець"),
    'a_quiz25': ("Музыкальный эксперт", "Music expert", "Музичний експерт"),
    'd_quiz': ("угадать песен в викторине: {n}", "guess songs in the quiz: {n}", "вгадати пісень у вікторині: {n}"),

    # --- плейлист по ссылке ---
    'bk_reading': ("📃 Читаю плейлист…", "📃 Reading the playlist…", "📃 Читаю плейлист…"),
    'bk_more': (" (показываю первые {shown})", " (showing the first {shown})", " (показую перші {shown})"),
    'bk_info': ("📃 <b>{title}</b>\nТреков: <b>{n}</b>{more}\n\nВыбери часть, я скачаю её по порядку (по {chunk} за раз). "
                "Остановить можно кнопкой.\nЛимит на сегодня: осталось {left} из {limit} треков.",
                "📃 <b>{title}</b>\nTracks: <b>{n}</b>{more}\n\nPick a part and I'll download it in order ({chunk} at a time). "
                "You can stop it with a button.\nToday's limit: {left} of {limit} tracks left.",
                "📃 <b>{title}</b>\nТреків: <b>{n}</b>{more}\n\nОбери частину, я завантажу її по черзі (по {chunk} за раз). "
                "Зупинити можна кнопкою.\nЛіміт на сьогодні: залишилось {left} з {limit} треків."),
    'bk_progress': ("⏬ <b>{title}</b>\nСкачиваю {i} из {n}…\n🎵 {track}", "⏬ <b>{title}</b>\nDownloading {i} of {n}…\n🎵 {track}",
                    "⏬ <b>{title}</b>\nЗавантажую {i} з {n}…\n🎵 {track}"),
    'bk_done': ("✅ Готово! Отправлено {ok} из {n}.\nМожно выбрать следующую часть:", "✅ Done! Sent {ok} of {n}.\nYou can pick the next part:",
                "✅ Готово! Надіслано {ok} з {n}.\nМожна обрати наступну частину:"),
    'bk_stopped': ("🛑 Остановлено. Отправлено {ok} из {n}.\nМожно выбрать другую часть:", "🛑 Stopped. Sent {ok} of {n}.\nYou can pick another part:",
                   "🛑 Зупинено. Надіслано {ok} з {n}.\nМожна обрати іншу частину:"),
    'bk_stop': ("🛑 Остановить", "🛑 Stop", "🛑 Зупинити"),
    'bk_limit': ("📦 Дневной лимит скачивания плейлистов: {limit} треков. Осталось {left}. Попробуй завтра.",
                 "📦 Daily playlist download limit: {limit} tracks. {left} left. Try again tomorrow.",
                 "📦 Денний ліміт завантаження плейлистів: {limit} треків. Залишилось {left}. Спробуй завтра."),
    'bk_running': ("⏳ Плейлист уже скачивается. Дождись конца или нажми «Остановить».",
                   "⏳ A playlist is already downloading. Wait for it to finish or tap «Stop».",
                   "⏳ Плейлист уже завантажується. Дочекайся кінця або натисни «Зупинити»."),
    'bk_private_only': ("📃 Плейлисты по ссылке скачиваю только в личных сообщениях.", "📃 I download playlists from links only in private messages.",
                        "📃 Плейлисти за посиланням завантажую лише в особистих повідомленнях."),
    'bk_empty': ("😕 В плейлисте не нашлось треков, которые я могу скачать.", "😕 No downloadable tracks found in the playlist.",
                 "😕 У плейлисті не знайшлося треків, які я можу завантажити."),
    'bk_expired': ("⌛ Список устарел. Пришли ссылку на плейлист ещё раз.", "⌛ This list has expired. Send the playlist link again.",
                   "⌛ Список застарів. Надішли посилання на плейлист ще раз."),

    # --- викторина ---
    'qz_question': ("🎮 <b>Угадай песню!</b>\nВремя: {sec} сек. Выбери вариант 👇", "🎮 <b>Guess the song!</b>\nTime: {sec} sec. Pick an option 👇",
                    "🎮 <b>Вгадай пісню!</b>\nЧас: {sec} сек. Обери варіант 👇"),
    'qz_question_series': ("🎮 <b>Вопрос {n} из {total}</b>\nВремя: {sec} сек. Выбери вариант 👇", "🎮 <b>Question {n} of {total}</b>\nTime: {sec} sec. Pick an option 👇",
                           "🎮 <b>Питання {n} з {total}</b>\nЧас: {sec} сек. Обери варіант 👇"),
    'qz_correct_popup': ("✅ Верно!", "✅ Correct!", "✅ Вірно!"),
    'qz_wrong_popup': ("❌ Не то. Ждём других!", "❌ Not it. Waiting for others!", "❌ Не те. Чекаємо на інших!"),
    'qz_already': ("Ты уже отвечал в этом раунде", "You already answered in this round", "Ти вже відповідав у цьому раунді"),
    'qz_over': ("Раунд уже закончился", "This round is already over", "Раунд уже закінчився"),
    'qz_win': ("✅ <b>{name}</b> угадал(а) и получает +{pts}!\n🎵 {answer}", "✅ <b>{name}</b> got it and earns +{pts}!\n🎵 {answer}",
               "✅ <b>{name}</b> вгадав(ла) і отримує +{pts}!\n🎵 {answer}"),
    'qz_timeout': ("⏰ Время вышло, никто не угадал.\n🎵 Это была песня: {answer}", "⏰ Time's up, nobody guessed.\n🎵 The song was: {answer}",
                   "⏰ Час вийшов, ніхто не вгадав.\n🎵 Це була пісня: {answer}"),
    'qz_wrong_private': ("❌ Не угадал.\n🎵 Правильный ответ: {answer}", "❌ Wrong.\n🎵 The right answer: {answer}",
                         "❌ Не вгадав.\n🎵 Правильна відповідь: {answer}"),
    'qz_right_private': ("✅ Верно!\n🎵 {answer}", "✅ Correct!\n🎵 {answer}", "✅ Вірно!\n🎵 {answer}"),
    'qz_download': ("⬇️ Скачать этот трек", "⬇️ Download this track", "⬇️ Завантажити цей трек"),
    'qz_final': ("🏁 <b>Игра окончена!</b>\nПравильных ответов: <b>{score} из {total}</b>", "🏁 <b>Game over!</b>\nCorrect answers: <b>{score} of {total}</b>",
                 "🏁 <b>Гру закінчено!</b>\nПравильних відповідей: <b>{score} з {total}</b>"),
    'qz_panel': ("🎮 <b>Викторина</b>\n\nУгадывай известные песни по 30-секундным отрывкам.\n🏆 Каждую неделю новый сезон с рейтингом, а ещё можно бросить вызов другу: ⚔️ Дуэль.\n\n{status}\n\nЧастота автовикторин:",
                 "🎮 <b>Music quiz</b>\n\nGuess well-known songs from 30-second clips.\n🏆 A new season with its own ranking starts every week, and you can challenge a friend: ⚔️ Duel.\n\n{status}\n\nAuto-quiz frequency:",
                 "🎮 <b>Музична вікторина</b>\n\nВгадуй відомі пісні за 30-секундними уривками.\n🏆 Кожного тижня новий сезон з рейтингом, а ще можна кинути виклик другові: ⚔️ Дуель.\n\n{status}\n\nЧастота автовікторин:"),
    'qz_status_on': ("🔔 Автовикторины: <b>включены</b>, {freq}", "🔔 Auto-quizzes: <b>on</b>, {freq}", "🔔 Автовікторини: <b>увімкнені</b>, {freq}"),
    'qz_status_off': ("🔕 Автовикторины: <b>выключены</b>", "🔕 Auto-quizzes: <b>off</b>", "🔕 Автовікторини: <b>вимкнені</b>"),
    'qz_freq_text': ("раз в {n} ч", "every {n} h", "раз на {n} год"),
    'qz_hours': ("{n} ч", "{n} h", "{n} год"),
    'qz_btn_play': ("▶️ Играть", "▶️ Play", "▶️ Грати"),
    'qz_btn_auto_on': ("🔕 Выключить автовикторины", "🔕 Turn auto-quizzes off", "🔕 Вимкнути автовікторини"),
    'qz_btn_auto_off': ("🔔 Включить автовикторины", "🔔 Turn auto-quizzes on", "🔔 Увімкнути автовікторини"),
    'qz_btn_top': ("🏆 Рейтинг", "🏆 Leaderboard", "🏆 Рейтинг"),
    'qz_only_admins': ("🔒 Менять настройки викторины могут только админы группы.", "🔒 Only group admins can change quiz settings.",
                       "🔒 Змінювати налаштування вікторини можуть лише адміни групи."),
    'qz_active': ("🎮 Раунд уже идёт, ответь на него.", "🎮 A round is already running, answer it.", "🎮 Раунд уже триває, дай відповідь на нього."),
    'qz_fail': ("😕 Не получилось подготовить вопрос (сервис с музыкой не отвечает). Попробуй позже.",
                "😕 Couldn't prepare a question (the music service isn't responding). Try again later.",
                "😕 Не вдалося підготувати питання (музичний сервіс не відповідає). Спробуй пізніше."),
    'qz_disabled': ("🎮 Викторина сейчас отключена администратором бота.", "🎮 The quiz is currently turned off by the bot admin.",
                    "🎮 Вікторину зараз вимкнено адміністратором бота."),
    'qz_cooldown': ("⏳ Следующий раунд можно начать через {sec} сек.", "⏳ The next round can start in {sec} sec.",
                    "⏳ Наступний раунд можна розпочати за {sec} сек."),
    'qz_top_title': ("🏆 <b>Рейтинг викторины</b>", "🏆 <b>Quiz leaderboard</b>", "🏆 <b>Рейтинг вікторини</b>"),
    'qz_top_empty': ("Пока никто не играл. Начни: /quiz", "Nobody has played yet. Start with /quiz", "Поки ніхто не грав. Почни: /quiz"),
    'qz_you': ("Твой результат: {points} очков, угадано {wins}", "Your result: {points} points, {wins} guessed", "Твій результат: {points} балів, вгадано {wins}"),
    'qz_player': ("Игрок", "Player", "Гравець"),
    # --- избранное ---
    'fv_title': ("❤️ <b>Избранное</b> ({n})", "❤️ <b>Favorites</b> ({n})", "❤️ <b>Обране</b> ({n})"),
    'fv_hint': ("Нажми на песню, чтобы получить её.", "Tap a song to get it.", "Натисни на пісню, щоб отримати її."),
    'fv_hint_edit': ("Режим удаления: нажми на песню, чтобы убрать её.", "Remove mode: tap a song to remove it.",
                     "Режим видалення: натисни на пісню, щоб прибрати її."),
    'fv_page': ("📤 Страница", "📤 This page", "📤 Сторінка"),
    'fv_shuffle': ("🔀 Случайные 10", "🔀 Random 10", "🔀 Випадкові 10"),
    'fv_edit': ("✏️ Изменить", "✏️ Edit", "✏️ Змінити"),
    'fv_done': ("✅ Готово", "✅ Done", "✅ Готово"),
    'fv_clear': ("🧹 Очистить всё", "🧹 Clear all", "🧹 Очистити все"),
    'fv_clear_ask': ("Очистить всё избранное ({n} песен)? Это нельзя отменить.", "Clear all favorites ({n} songs)? This can't be undone.",
                     "Очистити все обране ({n} пісень)? Це не можна скасувати."),
    'fv_searching': ("🔎 Ищу «{q}»…", "🔎 Searching “{q}”…", "🔎 Шукаю «{q}»…"),
    'fv_not_found': ("😕 Не нашёл эту песню. Попробуй найти её через поиск.", "😕 Couldn't find this song. Try finding it with search.",
                     "😕 Не знайшов цю пісню. Спробуй знайти її через пошук."),
    'fv_gone': ("😕 Этой песни уже нет в избранном.", "😕 This song is no longer in favorites.", "😕 Цієї пісні вже немає в обраному."),

    # --- плейлисты: новый интерфейс ---
    'pl_edit': ("✏️ Изменить", "✏️ Edit", "✏️ Змінити"),
    'pl_done': ("✅ Готово", "✅ Done", "✅ Готово"),
    'pl_shuffle': ("🔀 Случайные 10", "🔀 Random 10", "🔀 Випадкові 10"),
    'pl_send_page': ("📤 Страница", "📤 This page", "📤 Сторінка"),
    'pl_send_all_n': ("📤 Все (до {n})", "📤 All (up to {n})", "📤 Усі (до {n})"),
    'pl_rename': ("🏷 Переименовать", "🏷 Rename", "🏷 Перейменувати"),
    'pl_ask_rename': ("✏️ Напиши новое название плейлиста (до 40 символов) или /cancel.",
                      "✏️ Send the new playlist name (up to 40 characters) or /cancel.",
                      "✏️ Напиши нову назву плейлиста (до 40 символів) або /cancel."),
    'pl_renamed': ("✅ Плейлист переименован: «{name}»", "✅ Playlist renamed: “{name}”", "✅ Плейлист перейменовано: «{name}»"),
    'pl_open': ("🎼 Открыть плейлист", "🎼 Open playlist", "🎼 Відкрити плейлист"),
    'pl_hint': ("Нажми на песню, чтобы получить её. 📨 отправить другу.", "Tap a song to get it. 📨 send to a friend.",
                "Натисни на пісню, щоб отримати її. 📨 надіслати другу."),
    'pl_hint_edit': ("Режим удаления: нажми на песню, чтобы убрать её.", "Remove mode: tap a song to remove it.",
                     "Режим видалення: натисни на пісню, щоб прибрати її."),
    # --- частота автовикторин ---
    'qz_every_usage': ("Формат: /quizevery 3 (раз в 3 часа, можно от 1 до 72). /quizevery off: выключить автовикторины.",
                       "Usage: /quizevery 3 (every 3 hours, from 1 to 72). /quizevery off: turn auto-quizzes off.",
                       "Формат: /quizevery 3 (раз на 3 години, можна від 1 до 72). /quizevery off: вимкнути автовікторини."),
    'qz_every_set': ("🔔 Готово: автовикторины включены, {freq}.", "🔔 Done: auto-quizzes are on, {freq}.", "🔔 Готово: автовікторини увімкнено, {freq}."),
    'qz_every_off': ("🔕 Автовикторины выключены.", "🔕 Auto-quizzes are off.", "🔕 Автовікторини вимкнено."),

    # --- сезоны викторины ---
    'qz_btn_duel': ("⚔️ Дуэль", "⚔️ Duel", "⚔️ Дуель"),
    'qz_btn_season': ("🏆 Сезон", "🏆 Season", "🏆 Сезон"),
    'qz_btn_alltime': ("🏅 За всё время", "🏅 All time", "🏅 За весь час"),
    'qz_season_title': ("🏆 <b>Сезон викторины</b>\n📅 {period} · {left}", "🏆 <b>Quiz season</b>\n📅 {period} · {left}",
                        "🏆 <b>Сезон вікторини</b>\n📅 {period} · {left}"),
    'qz_season_left': ("осталось дней: {n}", "days left: {n}", "залишилось днів: {n}"),
    'qz_season_you': ("Ты: <b>{place}-е место</b> · {points} очк.", "You: <b>#{place}</b> · {points} pts",
                      "Ти: <b>{place}-те місце</b> · {points} очк."),
    'qz_season_none': ("Ты пока не играл в этом сезоне. Начни: /quiz", "You haven't played this season yet. Start with /quiz",
                       "Ти ще не грав цього сезону. Почни: /quiz"),
    'qz_season_empty': ("В этом сезоне пока никто не играл. Начни: /quiz", "Nobody has played this season yet. Start with /quiz",
                        "Цього сезону ще ніхто не грав. Почни: /quiz"),
    'qz_season_end_group': ("🏁 <b>Сезон викторины завершён</b> ({period})\n\n🥇 Чемпион: <b>{name}</b> — {points} очк.{rest}\n\nНовый сезон уже идёт!",
                            "🏁 <b>The quiz season is over</b> ({period})\n\n🥇 Champion: <b>{name}</b> — {points} pts{rest}\n\nA new season has already started!",
                            "🏁 <b>Сезон вікторини завершено</b> ({period})\n\n🥇 Чемпіон: <b>{name}</b> — {points} очк.{rest}\n\nНовий сезон уже триває!"),
    'qz_season_end_user': ("🏁 <b>Сезон викторины завершён</b> ({period})\n\nТвоё место: <b>{place} из {total}</b> · {points} очк.\n🥇 Чемпион сезона: <b>{champ}</b>\n\nНовый сезон уже идёт: /quiz",
                           "🏁 <b>The quiz season is over</b> ({period})\n\nYour place: <b>{place} of {total}</b> · {points} pts\n🥇 Season champion: <b>{champ}</b>\n\nA new season has already started: /quiz",
                           "🏁 <b>Сезон вікторини завершено</b> ({period})\n\nТвоє місце: <b>{place} з {total}</b> · {points} очк.\n🥇 Чемпіон сезону: <b>{champ}</b>\n\nНовий сезон уже триває: /quiz"),

    # --- дуэли ---
    'du_preparing': ("⚔️ Готовлю вопросы для дуэли…", "⚔️ Preparing duel questions…", "⚔️ Готую питання для дуелі…"),
    'du_ready': ("⚔️ <b>Дуэль готова!</b>\n{n} вопросов, на каждый {sec} сек. Побеждает тот, кто угадает больше песен, при равенстве — кто быстрее.\n\n"
                 "Отправь вызов другу кнопкой ниже или перешли ему ссылку:\n{link}",
                 "⚔️ <b>The duel is ready!</b>\n{n} questions, {sec} sec each. Whoever guesses more songs wins; on a tie, the faster one.\n\n"
                 "Send the challenge to a friend with the button below or forward this link:\n{link}",
                 "⚔️ <b>Дуель готова!</b>\n{n} питань, по {sec} сек на кожне. Перемагає той, хто вгадає більше пісень, а за рівності — хто швидший.\n\n"
                 "Надішли виклик другові кнопкою нижче або перешли йому посилання:\n{link}"),
    'du_btn_share': ("📨 Отправить вызов", "📨 Send challenge", "📨 Надіслати виклик"),
    'du_btn_cancel': ("✖️ Отменить вызов", "✖️ Cancel challenge", "✖️ Скасувати виклик"),
    'du_btn_accept': ("⚔️ Принять вызов", "⚔️ Accept challenge", "⚔️ Прийняти виклик"),
    'du_btn_rematch': ("🔁 Реванш", "🔁 Rematch", "🔁 Реванш"),
    'du_group_challenge': ("⚔️ <b>{name} вызывает на музыкальную дуэль!</b>\n{n} вопросов, по {sec} сек на ответ. Побеждает тот, кто угадает больше песен.\n\n"
                           "👇 Нажми, чтобы принять вызов",
                           "⚔️ <b>{name} challenges you to a music duel!</b>\n{n} questions, {sec} sec per answer. Whoever guesses more songs wins.\n\n"
                           "👇 Tap to accept the challenge",
                           "⚔️ <b>{name} кличе на музичну дуель!</b>\n{n} питань, по {sec} сек на відповідь. Перемагає той, хто вгадає більше пісень.\n\n"
                           "👇 Натисни, щоб прийняти виклик"),
    'du_group_hint': ("\n\n⚠️ {name}, чтобы играть, сначала запусти бота: нажми кнопку ниже и «Старт».",
                      "\n\n⚠️ {name}, to play, start the bot first: tap the button below and press Start.",
                      "\n\n⚠️ {name}, щоб грати, спочатку запусти бота: натисни кнопку нижче й «Старт»."),
    'du_inline_title': ("⚔️ Вызвать на музыкальную дуэль", "⚔️ Challenge to a music duel", "⚔️ Кликати на музичну дуель"),
    'du_inline_desc': ("{n} вопросов: кто угадает больше песен", "{n} questions: who guesses more songs", "{n} питань: хто вгадає більше пісень"),
    'du_inline_msg': ("⚔️ <b>{name} вызывает тебя на музыкальную дуэль!</b>\n{n} вопросов, по {sec} сек на ответ. Побеждает тот, кто угадает больше песен.\n\n"
                      "👇 Нажми, чтобы принять вызов",
                      "⚔️ <b>{name} challenges you to a music duel!</b>\n{n} questions, {sec} sec per answer. Whoever guesses more songs wins.\n\n"
                      "👇 Tap to accept the challenge",
                      "⚔️ <b>{name} кличе тебе на музичну дуель!</b>\n{n} питань, по {sec} сек на відповідь. Перемагає той, хто вгадає більше пісень.\n\n"
                      "👇 Натисни, щоб прийняти виклик"),
    'du_own_wait': ("⏳ Это твой вызов. Отправь его другу: дуэль начнётся, когда он согласится.",
                    "⏳ This is your challenge. Send it to a friend: the duel starts once they accept.",
                    "⏳ Це твій виклик. Надішли його другові: дуель почнеться, коли він погодиться."),
    'du_gone': ("😕 Эта дуэль уже недоступна: возможно, её отменили или срок вышел. Создай новую: /duel",
                "😕 This duel is no longer available: it may have been cancelled or expired. Create a new one: /duel",
                "😕 Ця дуель уже недоступна: можливо, її скасували або строк вийшов. Створи нову: /duel"),
    'du_taken': ("😕 В этой дуэли уже есть соперник. Создай свою: /duel", "😕 This duel already has an opponent. Create your own: /duel",
                 "😕 У цій дуелі уже є суперник. Створи свою: /duel"),
    'du_started': ("⚔️ <b>Дуэль: {me} против {opp}</b>\n{n} вопросов, по {sec} сек на ответ. Побеждает тот, кто угадает больше, при равенстве — кто быстрее.\n\n"
                   "Играть можно в любое время: вы отвечаете на одни и те же вопросы по отдельности.",
                   "⚔️ <b>Duel: {me} vs {opp}</b>\n{n} questions, {sec} sec per answer. Whoever guesses more wins; on a tie, the faster one.\n\n"
                   "You can play any time: you each answer the same questions separately.",
                   "⚔️ <b>Дуель: {me} проти {opp}</b>\n{n} питань, по {sec} сек на відповідь. Перемагає той, хто вгадає більше, а за рівності — хто швидший.\n\n"
                   "Грати можна будь-коли: ви відповідаєте на одні й ті самі питання окремо."),
    'du_question': ("⚔️ <b>Дуэль: вопрос {n} из {total}</b>\nВремя: {sec} сек. Выбери вариант 👇", "⚔️ <b>Duel: question {n} of {total}</b>\nTime: {sec} sec. Pick an option 👇",
                    "⚔️ <b>Дуель: питання {n} з {total}</b>\nЧас: {sec} сек. Обери варіант 👇"),
    'du_right': ("✅ Верно!\n🎵 {answer}", "✅ Correct!\n🎵 {answer}", "✅ Вірно!\n🎵 {answer}"),
    'du_wrong': ("❌ Не угадал.\n🎵 {answer}", "❌ Wrong.\n🎵 {answer}", "❌ Не вгадав.\n🎵 {answer}"),
    'du_timeout': ("⏰ Время вышло.\n🎵 {answer}", "⏰ Time's up.\n🎵 {answer}", "⏰ Час вийшов.\n🎵 {answer}"),
    'du_running': ("▶️ Вопрос уже идёт: отвечай на него", "▶️ A question is already running: answer it", "▶️ Питання вже триває: відповідай на нього"),
    'du_finished': ("Ты уже доиграл эту дуэль", "You've already finished this duel", "Ти вже дограв цю дуель"),
    'du_wait_opp': ("🏁 <b>Ты ответил на все вопросы!</b>\nТвой результат: <b>{score} из {total}</b> ({time} с).\n⏳ Ждём соперника: {opp}. Я напишу, когда он закончит.",
                    "🏁 <b>You've answered all the questions!</b>\nYour result: <b>{score} of {total}</b> ({time} s).\n⏳ Waiting for your opponent: {opp}. I'll message you when they finish.",
                    "🏁 <b>Ти відповів на всі питання!</b>\nТвій результат: <b>{score} з {total}</b> ({time} с).\n⏳ Чекаємо суперника: {opp}. Я напишу, коли він закінчить."),
    'du_result': ("{head}\n\n{me}: <b>{my_score} из {total}</b> · {my_time} с\n{opp}: <b>{opp_score} из {total}</b> · {opp_time} с",
                  "{head}\n\n{me}: <b>{my_score} of {total}</b> · {my_time} s\n{opp}: <b>{opp_score} of {total}</b> · {opp_time} s",
                  "{head}\n\n{me}: <b>{my_score} з {total}</b> · {my_time} с\n{opp}: <b>{opp_score} з {total}</b> · {opp_time} с"),
    'du_result_win': ("🏆 <b>Ты победил!</b>", "🏆 <b>You won!</b>", "🏆 <b>Ти переміг!</b>"),
    'du_result_lose': ("😔 <b>Победил соперник</b>", "😔 <b>Your opponent won</b>", "😔 <b>Переміг суперник</b>"),
    'du_result_draw': ("🤝 <b>Ничья!</b>", "🤝 <b>It's a draw!</b>", "🤝 <b>Рівна гра!</b>"),
    'du_bonus': ("+{pts} очка в рейтинг сезона", "+{pts} points in the season ranking", "+{pts} очка до рейтингу сезону"),
    'du_expired_note': ("⌛ Дуэль закрыта по времени: кто-то не успел доиграть.",
                        "⌛ The duel was closed on time: someone didn't finish.",
                        "⌛ Дуель закрито за часом: хтось не встиг дограти."),
    'du_rematch_msg': ("🔁 <b>{name} предлагает реванш!</b>\n{n} вопросов, по {sec} сек. Принимаешь?",
                       "🔁 <b>{name} offers a rematch!</b>\n{n} questions, {sec} sec each. Accept?",
                       "🔁 <b>{name} пропонує реванш!</b>\n{n} питань, по {sec} сек. Приймаєш?"),
    'du_rematch_sent': ("🔁 Реванш отправлен сопернику. Напишу, когда он примет вызов.", "🔁 Rematch sent to your opponent. I'll message you when they accept.",
                        "🔁 Реванш надіслано супернику. Напишу, коли він прийме виклик."),
    'du_rematch_used': ("🔁 Реванш уже предложен", "🔁 Rematch already offered", "🔁 Реванш уже запропоновано"),
    'du_cancelled': ("✖️ Вызов отменён.", "✖️ Challenge cancelled.", "✖️ Виклик скасовано."),
    'du_too_many': ("⚔️ У тебя уже несколько открытых вызовов. Дождись ответа друзей или отмени лишние.",
                    "⚔️ You already have several open challenges. Wait for your friends to answer or cancel some.",
                    "⚔️ У тебе вже кілька відкритих викликів. Дочекайся відповіді друзів або скасуй зайві."),
    'du_unreachable': ("⚠️ Не получилось написать сопернику: он, возможно, не запускал бота.",
                       "⚠️ Couldn't message your opponent: they may not have started the bot.",
                       "⚠️ Не вдалося написати супернику: він, можливо, не запускав бота."),

    # --- похожие треки ---
    'b_similar': ("🔮 Похожие", "🔮 Similar", "🔮 Схожі"),
    'sim_wait': ("🔮 Подбираю похожее…", "🔮 Looking for similar tracks…", "🔮 Підбираю схоже…"),
    'sim_title': ("🔮 <b>Похожее на «{track}»</b>\n\n{items}\n\n👇 Нажми на номер, чтобы найти трек",
                  "🔮 <b>Similar to “{track}”</b>\n\n{items}\n\n👇 Tap a number to find the track",
                  "🔮 <b>Схоже на «{track}»</b>\n\n{items}\n\n👇 Натисни на номер, щоб знайти трек"),
    'sim_none': ("😕 Не нашёл похожих треков. Попробуй другой трек.", "😕 Couldn't find similar tracks. Try another track.",
                 "😕 Не знайшов схожих треків. Спробуй інший трек."),

    # --- итоги недели и месяца ---
    'p_recap': ("📊 Итоги", "📊 Recap", "📊 Підсумки"),
    'rc_week': ("📅 Неделя", "📅 Week", "📅 Тиждень"),
    'rc_month': ("🗓 Месяц", "🗓 Month", "🗓 Місяць"),
    'rc_title_week': ("📊 <b>Итоги недели</b>\n<i>{period}</i>", "📊 <b>Your week in music</b>\n<i>{period}</i>", "📊 <b>Підсумки тижня</b>\n<i>{period}</i>"),
    'rc_title_month': ("📊 <b>Итоги месяца</b>\n<i>{period}</i>", "📊 <b>Your month in music</b>\n<i>{period}</i>", "📊 <b>Підсумки місяця</b>\n<i>{period}</i>"),
    'rc_empty': ("📭 За этот период ты ничего не скачивал. Найди первый трек: напиши название!",
                 "📭 You haven't downloaded anything in this period. Find your first track: type a name!",
                 "📭 За цей період ти нічого не завантажував. Знайди перший трек: напиши назву!"),
    'rc_tracks': ("🎵 Скачано треков: <b>{n}</b>{delta}", "🎵 Tracks downloaded: <b>{n}</b>{delta}", "🎵 Завантажено треків: <b>{n}</b>{delta}"),
    'rc_delta': ("<i>({sign}{n} к прошлому периоду)</i>", "<i>({sign}{n} vs previous period)</i>", "<i>({sign}{n} до минулого періоду)</i>"),
    'rc_days': ("📅 Активных дней: <b>{n}</b> из {span}", "📅 Active days: <b>{n}</b> of {span}", "📅 Активних днів: <b>{n}</b> з {span}"),
    'rc_searches': ("🔎 Поисков: <b>{n}</b>", "🔎 Searches: <b>{n}</b>", "🔎 Пошуків: <b>{n}</b>"),
    'rc_artists': ("🎤 <b>Чаще всего слушал</b>", "🎤 <b>Most played artists</b>", "🎤 <b>Найчастіше слухав</b>"),
    'rc_songs': ("🔥 <b>Любимые песни</b>", "🔥 <b>Favorite songs</b>", "🔥 <b>Улюблені пісні</b>"),
    'rc_quiz': ("🎮 Очков викторины в этом сезоне: <b>{n}</b>", "🎮 Quiz points this season: <b>{n}</b>", "🎮 Очок вікторини цього сезону: <b>{n}</b>"),
    'rc_auto_on': ("🔔 Итоги приходят сами: вкл", "🔔 Auto-send recaps: on", "🔔 Підсумки надходять самі: увімк"),
    'rc_auto_off': ("🔕 Присылать итоги самому: выкл", "🔕 Auto-send recaps: off", "🔕 Надсилати підсумки самому: вимк"),
    'rc_clear_old': ("🧹 Старше месяца", "🧹 Older than a month", "🧹 Старше місяця"),
    'rc_clear': ("🗑 Очистить всё", "🗑 Clear everything", "🗑 Очистити все"),
    'rc_yes': ("✅ Да, очистить", "✅ Yes, clear", "✅ Так, очистити"),
    'rc_clear_ask': ("🗑 <b>Очистить историю?</b>\nУдалю список скачанных треков ({n}) и журнал поиска. Избранное, плейлисты и уже полученные достижения останутся. "
                     "Счётчик треков, серия дней и подборки «Что послушать» начнутся заново.\n\nЭто нельзя отменить.",
                     "🗑 <b>Clear your history?</b>\nI'll delete your list of downloaded tracks ({n}) and the search log. Favorites, playlists and achievements you've already earned will stay. "
                     "The track counter, day streak and «What to listen to» picks will start over.\n\nThis can't be undone.",
                     "🗑 <b>Очистити історію?</b>\nВидалю список завантажених треків ({n}) і журнал пошуку. Обране, плейлисти й вже отримані досягнення залишаться. "
                     "Лічильник треків, серія днів і добірки «Що послухати» почнуться заново.\n\nЦе не можна скасувати."),
    'rc_cleared': ("🗑 История очищена: удалено записей {n}.", "🗑 History cleared: {n} records deleted.", "🗑 Історію очищено: видалено записів {n}."),
    'rc_old_done': ("🧹 Удалено записей старше месяца: {n}.", "🧹 Records older than a month deleted: {n}.", "🧹 Видалено записів старше місяця: {n}."),

    # --- достижения за дуэли и сезоны ---
    'a_duel1': ("Дуэлянт", "Duelist", "Дуелянт"),
    'a_duel10': ("Мастер дуэлей", "Duel master", "Майстер дуелей"),
    'a_champ': ("Чемпион сезона", "Season champion", "Чемпіон сезону"),
    'd_duel': ("победить в дуэлях: {n}", "win duels: {n}", "перемогти в дуелях: {n}"),
    'd_champ': ("выиграть сезон викторины: {n}", "win a quiz season: {n}", "виграти сезон вікторини: {n}"),

    # --- уровни сложности викторины ---
    'qz_lvl_easy': ("🟢 Лёгкий", "🟢 Easy", "🟢 Легкий"),
    'qz_lvl_medium': ("🟡 Средний", "🟡 Medium", "🟡 Середній"),
    'qz_lvl_hard': ("🔴 Сложный", "🔴 Hard", "🔴 Складний"),
    'qz_lvl_vote_btn': ("🗳 По голосованию", "🗳 By vote", "🗳 За голосуванням"),
    'qz_level_line': ("🎚 Сложность: <b>{level}</b> · вопросов в игре: {n}", "🎚 Difficulty: <b>{level}</b> · questions per game: {n}",
                      "🎚 Складність: <b>{level}</b> · питань у грі: {n}"),
    'qz_level_vote': ("🗳 Сложность: <b>по голосованию</b>: участники выбирают её перед каждой игрой",
                      "🗳 Difficulty: <b>by vote</b>: members choose it before every game",
                      "🗳 Складність: <b>за голосуванням</b>: учасники обирають її перед кожною грою"),
    'qz_vote_title': ("🗳 <b>Выберите сложность викторины</b>\nГолосование идёт {sec} сек: побеждает вариант с большим числом голосов, при ничьей — средний.\n\n"
                      "🟢 Лёгкий: {e} вопр. · 🟡 Средний: {m} · 🔴 Сложный: {h}",
                      "🗳 <b>Choose the quiz difficulty</b>\nVoting lasts {sec} sec: the option with the most votes wins, on a tie the medium one.\n\n"
                      "🟢 Easy: {e} questions · 🟡 Medium: {m} · 🔴 Hard: {h}",
                      "🗳 <b>Оберіть складність вікторини</b>\nГолосування триває {sec} сек: перемагає варіант з більшою кількістю голосів, а за рівності — середній.\n\n"
                      "🟢 Легкий: {e} пит. · 🟡 Середній: {m} · 🔴 Складний: {h}"),
    'qz_vote_result': ("✅ Выбрана сложность: <b>{level}</b>\nГолоса: 🟢 {e} · 🟡 {m} · 🔴 {h}\n\nПоехали!",
                       "✅ Difficulty chosen: <b>{level}</b>\nVotes: 🟢 {e} · 🟡 {m} · 🔴 {h}\n\nLet's go!",
                       "✅ Обрано складність: <b>{level}</b>\nГолоси: 🟢 {e} · 🟡 {m} · 🔴 {h}\n\nПоїхали!"),
    'qz_vote_none': ("🗳 Никто не проголосовал, играем на уровне: <b>{level}</b>\n\nПоехали!",
                     "🗳 Nobody voted, we play on: <b>{level}</b>\n\nLet's go!",
                     "🗳 Ніхто не проголосував, граємо на рівні: <b>{level}</b>\n\nПоїхали!"),
    'qz_vote_popup': ("Твой голос: {level}", "Your vote: {level}", "Твій голос: {level}"),
    'qz_vote_over': ("Голосование уже закончилось", "Voting is already over", "Голосування вже закінчилося"),
    'qz_series_group_final': ("🏁 <b>Игра окончена!</b> ({level}, вопросов: {total})\n\n{rows}", "🏁 <b>Game over!</b> ({level}, questions: {total})\n\n{rows}",
                              "🏁 <b>Гру закінчено!</b> ({level}, питань: {total})\n\n{rows}"),
    'qz_series_idle': ("😴 Никто не отвечал, игра остановлена.", "😴 Nobody answered, the game has stopped.", "😴 Ніхто не відповідав, гру зупинено."),
}



# Random feature tips appended to the /start greeting (ru, en, uk).
START_PROMOS = {
    'ru': (
        "\u0425\u043e\u0447\u0435\u0448\u044c \u0443\u0437\u043d\u0430\u0442\u044c, \u043a\u0430\u043a\u0438\u0435 \u0442\u0440\u0435\u043a\u0438 \u0447\u0430\u0449\u0435 \u0438\u0449\u0443\u0442? \u041d\u0430\u0436\u043c\u0438 \u00ab\u041f\u043e\u043f\u0443\u043b\u044f\u0440\u043d\u043e\u0435\u00bb \u0432 \u043c\u0435\u043d\u044e.",
        "\u0421\u043e\u0445\u0440\u0430\u043d\u044f\u0439 \u043b\u044e\u0431\u0438\u043c\u044b\u0435 \u0442\u0440\u0435\u043a\u0438 \u0432 \u00ab\u041f\u0440\u043e\u0444\u0438\u043b\u0435\u00bb \u2192 \u00ab\u0418\u0437\u0431\u0440\u0430\u043d\u043d\u043e\u0435\u00bb.",
        "\u0421\u043e\u0431\u0438\u0440\u0430\u0439 \u0442\u0440\u0435\u043a\u0438 \u0432 \u043f\u043b\u0435\u0439\u043b\u0438\u0441\u0442\u044b \u2014 \u043d\u0430\u0436\u043c\u0438 \u00ab\u041f\u043b\u0435\u0439\u043b\u0438\u0441\u0442\u044b\u00bb.",
        "\u041d\u0435 \u0437\u043d\u0430\u0435\u0448\u044c, \u0447\u0442\u043e \u043f\u043e\u0441\u043b\u0443\u0448\u0430\u0442\u044c? \u041f\u043e\u043f\u0440\u043e\u0431\u0443\u0439 \u00ab\u0427\u0442\u043e \u043f\u043e\u0441\u043b\u0443\u0448\u0430\u0442\u044c\u00bb \u0432 \u043c\u0435\u043d\u044e.",
        "\u0423\u0433\u0430\u0434\u0430\u0439 \u043f\u0435\u0441\u043d\u044e \u0432 \u043c\u0443\u0437\u044b\u043a\u0430\u043b\u044c\u043d\u043e\u0439 \u0432\u0438\u043a\u0442\u043e\u0440\u0438\u043d\u0435 \u2014 \u043e\u0442\u043a\u0440\u043e\u0439 \u00ab\u0412\u0438\u043a\u0442\u043e\u0440\u0438\u043d\u0443\u00bb.",
    ),
    'en': (
        "Want to see what tracks people search for most? Tap 'Popular' in the menu.",
        "Save tracks you like in Profile > Favorites.",
        "Build a collection of tracks: tap Playlists in the menu.",
        "Not sure what to listen to? Try Suggestions in the menu.",
        "Guess the song in Music Quiz from the menu.",
    ),
    'uk': (
        "\u0425\u043e\u0447\u0435\u0448 \u0434\u0456\u0437\u043d\u0430\u0442\u0438\u0441\u044f, \u044f\u043a\u0456 \u0442\u0440\u0435\u043a\u0438 \u0448\u0443\u043a\u0430\u044e\u0442\u044c \u043d\u0430\u0439\u0447\u0430\u0441\u0442\u0456\u0448\u0435? \u041d\u0430\u0442\u0438\u0441\u043d\u0438 \u00ab\u041f\u043e\u043f\u0443\u043b\u044f\u0440\u043d\u0435\u00bb \u0443 \u043c\u0435\u043d\u044e.",
        "\u0417\u0431\u0435\u0440\u0456\u0433\u0430\u0439 \u0443\u043b\u044e\u0431\u043b\u0435\u043d\u0456 \u0442\u0440\u0435\u043a\u0438 \u0443 \u00ab\u041f\u0440\u043e\u0444\u0456\u043b\u0456\u00bb \u2192 \u00ab\u041e\u0431\u0440\u0430\u043d\u0435\u00bb.",
        "\u0421\u0442\u0432\u043e\u0440\u044e\u0439 \u043f\u043b\u0435\u0439\u043b\u0438\u0441\u0442\u0438 \u2014 \u043d\u0430\u0442\u0438\u0441\u043d\u0438 \u00ab\u041f\u043b\u0435\u0439\u043b\u0438\u0441\u0442\u0438\u00bb.",
        "\u041d\u0435 \u0437\u043d\u0430\u0454\u0448, \u0449\u043e \u043f\u043e\u0441\u043b\u0443\u0445\u0430\u0442\u0438? \u0421\u043f\u0440\u043e\u0431\u0443\u0439 \u00ab\u041f\u0440\u043e\u043f\u043e\u0437\u0438\u0446\u0456\u0457\u00bb \u0443 \u043c\u0435\u043d\u044e.",
        "\u0412\u0433\u0430\u0434\u0430\u0439 \u043f\u0456\u0441\u043d\u044e \u0443 \u043c\u0443\u0437\u0438\u0447\u043d\u0456\u0439 \u0432\u0456\u043a\u0442\u043e\u0440\u0438\u043d\u0456 \u2014 \u0432\u0456\u0434\u043a\u0440\u0438\u0439 \u00ab\u0412\u0456\u043a\u0442\u043e\u0440\u0438\u043d\u0443\u00bb.",
    ),
}
