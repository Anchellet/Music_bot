"""Все тексты бота на русском, английском и украинском."""

DEFAULT_LANG = 'ru'


LANGS = {'ru': '🇷🇺 Русский', 'en': '🇬🇧 English', 'uk': '🇺🇦 Українська'}


LANG_ORDER = ('ru', 'en', 'uk')


_T = {
    # --- главное меню ---
    'm_search': ("🎵 Поиск музыки", "🎵 Music search", "🎵 Пошук музики"),
    'm_shazam': ("🎤 Shazam (по аудио)", "🎤 Shazam (by audio)", "🎤 Shazam (за аудіо)"),
    'm_edit': ("✏️ Редактировать названия", "✏️ Edit track names", "✏️ Редагувати назви"),
    'm_playlists': ("🎼 Плейлисты", "🎼 Playlists", "🎼 Плейлисти"),
    'm_suggest': ("💡 Предложения послушать", "💡 Suggestions for you", "💡 Пропозиції послухати"),
    'm_profile': ("👤 Мой профиль", "👤 My profile", "👤 Мій профіль"),
    'm_top': ("🔥 Топ запросов", "🔥 Top requests", "🔥 Топ запитів"),
    'm_help': ("❓ Помощь", "❓ Help", "❓ Допомога"),

    # --- приветствие и помощь ---
    'welcome': (
        "🎶 <b>Привет, {name}! Я музыкальный бот.</b>\n\nВот что я умею:\n"
        "🔎 Найти и скачать трек: просто напиши название или пришли ссылку\n"
        "🎤 Узнать песню по записи: отправь голосовое или аудио\n"
        "📜 Показать текст песни и ℹ️ рассказать об исполнителе\n"
        "🎼 Плейлисты и общий плейлист для групп\n"
        "💡 Подобрать, что послушать\n"
        "🏆 Достижения и 🔔 уведомления о новинках\n"
        "⚡ Работать в любом чате: набери {bot} и название\n\n<i>Версия {version}</i>",
        "🎶 <b>Hi, {name}! I'm a music bot.</b>\n\nWhat I can do:\n"
        "🔎 Find and download a track: just type a name or send a link\n"
        "🎤 Recognize a song: send a voice message or audio\n"
        "📜 Show lyrics and ℹ️ tell you about the artist\n"
        "🎼 Playlists and a shared playlist for groups\n"
        "💡 Suggest what to listen to\n"
        "🏆 Achievements and 🔔 new release alerts\n"
        "⚡ Work in any chat: type {bot} and a song name\n\n<i>Version {version}</i>",
        "🎶 <b>Привіт, {name}! Я музичний бот.</b>\n\nОсь що я вмію:\n"
        "🔎 Знайти й завантажити трек: просто напиши назву або надішли посилання\n"
        "🎤 Впізнати пісню за записом: надішли голосове або аудіо\n"
        "📜 Показати текст пісні та ℹ️ розповісти про виконавця\n"
        "🎼 Плейлисти та спільний плейлист для груп\n"
        "💡 Підібрати, що послухати\n"
        "🏆 Досягнення та 🔔 сповіщення про новинки\n"
        "⚡ Працювати в будь-якому чаті: набери {bot} і назву\n\n<i>Версія {version}</i>"),
    'help': (
        "💡 <b>Как мной пользоваться</b>\n\n"
        "🔎 <b>Поиск.</b> Напиши название трека или «автор + название».\n"
        "🔗 <b>Ссылка.</b> Пришли ссылку на YouTube или SoundCloud.\n"
        "🎤 <b>Shazam.</b> Отправь голосовое или аудио с играющей музыкой.\n"
        "✏️ <b>Редактор.</b> Меню «Редактировать названия»: поменяю название, автора и обложку.\n"
        "📜 <b>Текст песни</b> и ℹ️ <b>об исполнителе</b>: кнопки под треком.\n"
        "🎼 <b>Плейлисты.</b> Кнопка «➕ В плейлист» под треком или пункт меню «Плейлисты».\n"
        "💡 <b>Предложения.</b> Подборка по твоим прошлым поискам.\n"
        "🔔 <b>Новинки.</b> В карточке исполнителя нажми «Следить за новинками».\n"
        "🏆 <b>Достижения</b> и 🌐 <b>язык</b>: в профиле или командой /lang.\n"
        "🎮 <b>Викторина.</b> Меню «Викторина» или /quiz: угадай песню по отрывку.\n"
        "📃 <b>Плейлист по ссылке.</b> Пришли ссылку на плейлист YouTube или SoundCloud, скачаю по частям.\n"
        "📨 В плейлисте у каждого трека есть кнопка «отправить другу».\n"
        "⚡ <b>Инлайн.</b> В любом чате набери {bot} и название.\n\n"
        "👥 <b>В группах:</b>\n/song название: найти трек\n/playlist: общий плейлист группы\n"
        "/add: ответом на аудио, чтобы добавить его в общий плейлист\n/artist имя: об исполнителе\n/quiz: викторина, /quizsettings: её настройки, /quizevery 3: частота в часах (для админов)\n\n"
        "✖️ /cancel отменяет текущее действие.",
        "💡 <b>How to use me</b>\n\n"
        "🔎 <b>Search.</b> Type a track name or «artist + title».\n"
        "🔗 <b>Link.</b> Send a YouTube or SoundCloud link.\n"
        "🎤 <b>Shazam.</b> Send a voice message or audio with music playing.\n"
        "✏️ <b>Editor.</b> Use «Edit track names»: I'll change the title, artist and cover.\n"
        "📜 <b>Lyrics</b> and ℹ️ <b>artist info</b>: buttons under a track.\n"
        "🎼 <b>Playlists.</b> The «➕ Add to playlist» button under a track or the «Playlists» menu item.\n"
        "💡 <b>Suggestions.</b> Picks based on your past searches.\n"
        "🔔 <b>New releases.</b> On an artist card tap «Follow new releases».\n"
        "🏆 <b>Achievements</b> and 🌐 <b>language</b>: in your profile or with /lang.\n"
        "🎮 <b>Quiz.</b> The «Quiz» menu item or /quiz: guess a song from a clip.\n"
        "📃 <b>Playlist by link.</b> Send a YouTube or SoundCloud playlist link and I'll download it in parts.\n"
        "📨 Every track in a playlist has a «send to a friend» button.\n"
        "⚡ <b>Inline.</b> In any chat type {bot} and a song name.\n\n"
        "👥 <b>In groups:</b>\n/song name: find a track\n/playlist: the group's shared playlist\n"
        "/add: reply to an audio to add it to the shared playlist\n/artist name: artist info\n/quiz: a quiz round, /quizsettings: its settings, /quizevery 3: frequency in hours (admins)\n\n"
        "✖️ /cancel cancels the current action.",
        "💡 <b>Як мною користуватися</b>\n\n"
        "🔎 <b>Пошук.</b> Напиши назву треку або «автор + назва».\n"
        "🔗 <b>Посилання.</b> Надішли посилання на YouTube або SoundCloud.\n"
        "🎤 <b>Shazam.</b> Надішли голосове або аудіо з музикою.\n"
        "✏️ <b>Редактор.</b> Меню «Редагувати назви»: змінюю назву, автора й обкладинку.\n"
        "📜 <b>Текст пісні</b> та ℹ️ <b>про виконавця</b>: кнопки під треком.\n"
        "🎼 <b>Плейлисти.</b> Кнопка «➕ До плейлиста» під треком або пункт меню «Плейлисти».\n"
        "💡 <b>Пропозиції.</b> Добірка за твоїми минулими пошуками.\n"
        "🔔 <b>Новинки.</b> У картці виконавця натисни «Стежити за новинками».\n"
        "🏆 <b>Досягнення</b> та 🌐 <b>мова</b>: у профілі або командою /lang.\n"
        "🎮 <b>Вікторина.</b> Пункт меню «Вікторина» або /quiz: вгадай пісню за уривком.\n"
        "📃 <b>Плейлист за посиланням.</b> Надішли посилання на плейлист YouTube або SoundCloud, завантажу частинами.\n"
        "📨 У плейлисті біля кожного треку є кнопка «надіслати другу».\n"
        "⚡ <b>Інлайн.</b> У будь-якому чаті набери {bot} і назву.\n\n"
        "👥 <b>У групах:</b>\n/song назва: знайти трек\n/playlist: спільний плейлист групи\n"
        "/add: відповіддю на аудіо, щоб додати його до спільного плейлиста\n/artist ім'я: про виконавця\n/quiz: вікторина, /quizsettings: її налаштування, /quizevery 3: частота в годинах (для адмінів)\n\n"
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
    'profile': ("👤 <b>Твой профиль</b>\n\n🆔 ID: <code>{uid}</code>\n📅 С нами с: <b>{since}</b>\n"
                "🎵 Скачано треков: <b>{tracks}</b>\n❤️ В избранном: <b>{favs}</b>\n🎼 Плейлистов: <b>{pls}</b>\n"
                "🏆 Достижений: <b>{ach}/{ach_total}</b>\n🔥 Серия дней: <b>{streak}</b>",
                "👤 <b>Your profile</b>\n\n🆔 ID: <code>{uid}</code>\n📅 With us since: <b>{since}</b>\n"
                "🎵 Tracks downloaded: <b>{tracks}</b>\n❤️ Favorites: <b>{favs}</b>\n🎼 Playlists: <b>{pls}</b>\n"
                "🏆 Achievements: <b>{ach}/{ach_total}</b>\n🔥 Day streak: <b>{streak}</b>",
                "👤 <b>Твій профіль</b>\n\n🆔 ID: <code>{uid}</code>\n📅 З нами з: <b>{since}</b>\n"
                "🎵 Завантажено треків: <b>{tracks}</b>\n❤️ В обраному: <b>{favs}</b>\n🎼 Плейлистів: <b>{pls}</b>\n"
                "🏆 Досягнень: <b>{ach}/{ach_total}</b>\n🔥 Серія днів: <b>{streak}</b>"),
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
    'a_streak7': ("Every day", "Every day", "Every day"),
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
    'qz_panel': ("🎮 <b>Викторина</b>\n\nУгадывай известные песни по 30-секундным отрывкам.\n\n{status}\n\nЧастота автовикторин:",
                 "🎮 <b>Music quiz</b>\n\nGuess well-known songs from 30-second clips.\n\n{status}\n\nAuto-quiz frequency:",
                 "🎮 <b>Музична вікторина</b>\n\nВгадуй відомі пісні за 30-секундними уривками.\n\n{status}\n\nЧастота автовікторин:"),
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
}


TEXTS = {code: {key: values[i] for key, values in _T.items()} for i, code in enumerate(LANG_ORDER)}


MENU_KEYS = ('m_search', 'm_shazam', 'm_edit', 'm_playlists', 'm_suggest', 'm_quiz', 'm_profile', 'm_top', 'm_help')


# любая кнопка меню на любом языке -> действие
MENU_LOOKUP = {TEXTS[code][key]: key for code in LANG_ORDER for key in MENU_KEYS}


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
        ("cancel", "Скасувати дію"),
    ],
}
