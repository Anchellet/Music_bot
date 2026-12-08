"""Artist catalogue and selection weights used to build quiz questions."""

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
