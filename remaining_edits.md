# Оставшиеся правки (4 файла)

## 1. achievements.py

В список `ACHIEVEMENTS` после строки с `quiz5` / `quiz25` добавь:

```python
    ('duel1', '⚔️', 'duel_wins', 1), ('duel10', '🤺', 'duel_wins', 10), ('champ', '🥇', 'quiz_champ', 1),
```

`METRIC_TEXT` замени на:

```python
METRIC_TEXT = {'tracks': 'd_tracks', 'streak': 'd_streak', 'artists': 'd_artists', 'playlists': 'd_playlists',
               'pltracks': 'd_pltracks', 'shazam': 'd_shazam', 'lyrics': 'd_lyrics', 'edits': 'd_edits', 'night': 'd_night',
               'quiz_correct': 'd_quiz', 'duel_wins': 'd_duel', 'quiz_champ': 'd_champ'}
```

## 2. bot.py

Рядом с `from quiz import quiz_scheduler` добавь:

```python
from duels import duel_scheduler
from recap import recap_scheduler
```

Там, где запускается поток `quiz_scheduler`, добавь два таких же потока (скопируй строку и замени имя функции):

```python
threading.Thread(target=duel_scheduler, daemon=True).start()
threading.Thread(target=recap_scheduler, daemon=True).start()
```

## 3. commands.py

В начало файла добавь `import re` (перед `import os`).

В функции `send_welcome` найди этот блок:

```python
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) > 1 and REF_CODE_RE.match(parts[1].strip()):
        try:
            record_ref(user.id, parts[1].strip(), is_new=not existed)
        except Exception as e:
            print(f"[ССЫЛКИ] {e}")
```

и замени на:

```python
    parts = (message.text or "").split(maxsplit=1)
    payload = parts[1].strip() if len(parts) > 1 else ""
    duel_match = re.match(r"^duel_(\d+)$", payload)
    if duel_match:
        from duels import accept_duel_link
        threading.Thread(target=accept_duel_link, args=(user, int(duel_match.group(1)), message.chat.id),
                         daemon=True).start()
        if existed:
            return                      # человек уже знает бота: приветствие не нужно, сразу дуэль
    elif payload and REF_CODE_RE.match(payload):
        try:
            record_ref(user.id, payload, is_new=not existed)
        except Exception as e:
            print(f"[ССЫЛКИ] {e}")
```

## 4. README.md

Добавь в таблицу файлов (по образцу соседних строк):

- `duels.py` — дуэли с другом: вызов в боте, по ссылке и инлайн, реванш, итоги, очки в сезон
- `recap.py` — итоги недели и месяца, рассылка по желанию, очистка истории
- `similar.py` — кнопка «🔮 Похожие» под треком

И заметки: викторина теперь с недельными сезонами (рейтинг сезона и за всё время, итоги в группах и в личке, достижение «Чемпион сезона»); время на ответ в викторине 60 секунд.
