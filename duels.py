"""Дуэли: двое отвечают на одни и те же вопросы, каждый в своём чате с ботом и когда удобно.
Побеждает тот, кто угадал больше песен, при равенстве тот, кто был быстрее.
Вызов отправляется кнопкой (инлайн в любой чат), ссылкой или командой /duel в группе.
Всё состояние хранится в базе, поэтому перезапуск бота дуэли не ломает."""
import json
import re
import threading
import time
from collections import OrderedDict
from io import BytesIO

from telebot import types

from achievements import bump, check_achievements
from config import DUEL_EXPIRE_HOURS, DUEL_QUESTIONS, QUIZ_ENABLED, QUIZ_ROUND_SEC, bot
from database import add_counter, add_quiz_points, add_user, bot_link, db, db_insert, db_write, get_lang
from errors import report_error, user_ctx
from helpers import h, safe_edit, short
from quiz import _addressed_to_me, _display_name, _download_preview, _label, make_question
from texts import tl

COLS = ("id", "p1", "p1_name", "p2", "p2_name", "status", "ts", "data", "s1", "s2", "t1", "t2",
        "i1", "i2", "q1", "q2", "f1", "f2", "m1", "m2")
BONUS_POINTS = 3                 # очки сезона победителю дуэли (плюс по 1 за каждую угаданную песню)
MAX_OPEN = 3                     # сколько неотвеченных вызовов может быть у одного человека
NEXT_DELAY = 2.5                 # пауза перед следующим вопросом
_audio = OrderedDict()           # (дуэль, номер вопроса) -> (байты, расширение): чтобы не качать отрывок дважды
_audio_lock = threading.Lock()
_rematched = set()


# =====================================================================
#  ХРАНЕНИЕ
# =====================================================================
def _row(duel_id):
    row = db(f"SELECT {', '.join(COLS)} FROM duels WHERE id = ?", (duel_id,), "one")
    return dict(zip(COLS, row)) if row else None


def _side(duel, user_id):
    if duel['p1'] == user_id:
        return '1'
    if duel['p2'] == user_id:
        return '2'
    return None


def _other(side):
    return '2' if side == '1' else '1'


def _total(duel):
    return len(json.loads(duel['data']))


def _open_count(user_id):
    return db("SELECT COUNT(*) FROM duels WHERE p1 = ? AND status = 'open'", (user_id,), "one")[0]


def _audio_put(duel_id, idx, data, ext):
    with _audio_lock:
        _audio[(duel_id, idx)] = (data, ext)
        while len(_audio) > 20:
            _audio.popitem(last=False)


def _audio_get(duel_id, idx):
    with _audio_lock:
        return _audio.get((duel_id, idx))


def _fmt_time(value):
    return f"{value:.1f}"


def _dm(user_id, text, markup=None):
    """Пишет человеку в личку. None, если не вышло (например, он не запускал бота)."""
    try:
        return bot.send_message(user_id, text, parse_mode='HTML', reply_markup=markup)
    except Exception as e:
        print(f"[ДУЭЛЬ ЛС {user_id}] {e}")
        return None


def _accept_markup(lang, duel_id):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(tl(lang, 'du_btn_accept'), url=bot_link(f"duel_{duel_id}")))
    return markup


def _own_markup(lang, duel_id):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(tl(lang, 'du_btn_share'), switch_inline_query=f"duel_{duel_id}"))
    markup.add(types.InlineKeyboardButton(tl(lang, 'du_btn_cancel'), callback_data=f"du_cancel_{duel_id}"))
    return markup


# =====================================================================
#  СОЗДАНИЕ И ПРИНЯТИЕ ВЫЗОВА
# =====================================================================
def create_duel(user, lang):
    """Готовит вопросы и возвращает id новой дуэли. Бросает исключение, если вопросы собрать не удалось."""
    questions, used = [], set()
    for _ in range(DUEL_QUESTIONS * 3):
        if len(questions) >= DUEL_QUESTIONS:
            break
        question = make_question()
        if question['answer']['id'] in used:
            continue
        used.add(question['answer']['id'])
        questions.append(question)
    if len(questions) < DUEL_QUESTIONS:
        raise RuntimeError("не получилось подготовить вопросы дуэли")
    data = [{'answer_idx': q['answer_idx'], 'ext': q['ext'],
             'options': [{k: t[k] for k in ('id', 'title', 'artist', 'preview')} for t in q['options']]}
            for q in questions]
    duel_id = db_insert("INSERT INTO duels (p1, p1_name, status, ts, data) VALUES (?, ?, 'open', ?, ?)",
                        (user.id, _display_name(user, lang), time.time(), json.dumps(data, ensure_ascii=False)))
    for i, question in enumerate(questions):
        _audio_put(duel_id, i, question['audio'], question['ext'])
    return duel_id


def new_duel(chat_id, user):
    """Создаёт вызов. В личке показывает кнопку «Отправить вызов», в группе публикует вызов с кнопкой «Принять»."""
    lang = get_lang(user.id)
    try:
        add_user(user.id, user.username, user.language_code)
        if not QUIZ_ENABLED:
            bot.send_message(chat_id, tl(lang, 'qz_disabled'))
            return
        if _open_count(user.id) >= MAX_OPEN:
            bot.send_message(chat_id, tl(lang, 'du_too_many'))
            return
        status = bot.send_message(chat_id, tl(lang, 'du_preparing'))
        try:
            duel_id = create_duel(user, lang)
        except Exception as e:
            print(f"[ДУЭЛЬ ПОДГОТОВКА] {e}")
            report_error("Дуэль: подготовка вопросов", e, user_ctx(user))
            safe_edit(tl(lang, 'qz_fail'), chat_id, status.message_id)
            return
        if chat_id > 0:
            safe_edit(tl(lang, 'du_ready', n=DUEL_QUESTIONS, sec=QUIZ_ROUND_SEC, link=bot_link(f"duel_{duel_id}")),
                      chat_id, status.message_id, _own_markup(lang, duel_id))
            return
        name = h(_display_name(user, lang))
        text = tl(lang, 'du_group_challenge', name=name, n=DUEL_QUESTIONS, sec=QUIZ_ROUND_SEC)
        if _dm(user.id, tl(lang, 'du_own_wait'), _own_markup(lang, duel_id)) is None:
            text += tl(lang, 'du_group_hint', name=name)          # автору сначала нужно запустить бота
        safe_edit(text, chat_id, status.message_id, _accept_markup(lang, duel_id))
    except Exception as e:
        print(f"[ДУЭЛЬ] {e}")
        report_error("Дуэль: создание", e, user_ctx(user))


def _send_start(duel, user_id):
    side = _side(duel, user_id)
    lang = get_lang(user_id)
    me, opp = duel['p' + side + '_name'], duel['p' + _other(side) + '_name']
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(tl(lang, 'qz_btn_play'), callback_data=f"du_go_{duel['id']}"))
    return _dm(user_id, tl(lang, 'du_started', me=h(me), opp=h(opp), n=_total(duel), sec=QUIZ_ROUND_SEC), markup) is not None


def accept_duel(user, duel_id, chat_id=None):
    """Человек принял вызов (по ссылке или кнопкой). Обоим приходит сообщение с кнопкой «Играть»."""
    chat_id = chat_id or user.id
    lang = get_lang(user.id)
    duel = _row(duel_id)
    if not duel or duel['status'] not in ('open', 'active'):
        bot.send_message(chat_id, tl(lang, 'du_gone'))
        return
    if duel['p1'] == user.id:
        if duel['status'] == 'open':
            bot.send_message(chat_id, tl(lang, 'du_own_wait'), reply_markup=_own_markup(lang, duel_id))
        else:
            _send_start(duel, user.id)
        return
    if duel['status'] == 'active':
        if duel['p2'] == user.id:
            _send_start(duel, user.id)                       # повторное нажатие: напоминаем про кнопку «Играть»
        else:
            bot.send_message(chat_id, tl(lang, 'du_taken'))
        return
    claimed = db_write("UPDATE duels SET p2 = ?, p2_name = ?, status = 'active', ts = ? WHERE id = ? AND status = 'open'",
                       (user.id, _display_name(user, lang), time.time(), duel_id))
    if not claimed:
        bot.send_message(chat_id, tl(lang, 'du_taken'))
        return
    duel = _row(duel_id)
    reached = _send_start(duel, duel['p1'])
    _send_start(duel, duel['p2'])
    if not reached:
        bot.send_message(chat_id, tl(lang, 'du_unreachable'))


def accept_duel_link(user, duel_id, chat_id):
    """Вход по ссылке t.me/бот?start=duel_N (вызывается из /start)."""
    try:
        add_user(user.id, user.username, user.language_code)
        accept_duel(user, duel_id, chat_id)
    except Exception as e:
        print(f"[ДУЭЛЬ ССЫЛКА] {e}")
        report_error("Дуэль: принятие вызова", e, user_ctx(user))


def cancel_duel(user, duel_id):
    duel = _row(duel_id)
    if not duel or duel['p1'] != user.id:
        return False
    return db_write("UPDATE duels SET status = 'cancelled' WHERE id = ? AND status = 'open'", (duel_id,)) > 0


# =====================================================================
#  ИГРА
# =====================================================================
def _send_clip(chat_id, clip, caption, markup):
    audio = BytesIO(clip[0])
    audio.name = f"quiz.{clip[1]}"
    try:
        return bot.send_voice(chat_id, audio, caption=caption, parse_mode='HTML', reply_markup=markup)
    except Exception as e:
        print(f"[ДУЭЛЬ] голосовым не вышло, шлю аудио: {e}")
        audio.seek(0)
        return bot.send_audio(chat_id, audio, caption=caption, parse_mode='HTML', reply_markup=markup,
                              title="???", performer="???")


def send_question(duel_id, user_id):
    """Отправляет игроку его следующий вопрос или завершает игру, если вопросы кончились."""
    duel = _row(duel_id)
    side = _side(duel, user_id) if duel else None
    if not duel or side is None or duel['status'] != 'active' or duel['f' + side]:
        return
    questions = json.loads(duel['data'])
    idx = duel['i' + side]
    if idx >= len(questions):
        _finish_player(duel_id, user_id)
        return
    # занимаем вопрос заранее: двойное нажатие «Играть» не отправит его дважды
    if not db_write(f"UPDATE duels SET q{side} = ? WHERE id = ? AND q{side} = 0 AND f{side} = 0 AND i{side} = ?",
                    (time.time(), duel_id, idx)):
        return
    lang = get_lang(user_id)
    question = questions[idx]
    answer = question['options'][question['answer_idx']]
    clip = _audio_get(duel_id, idx) or _download_preview(answer)
    if not clip:                                              # отрывок недоступен: пропускаем вопрос
        db(f"UPDATE duels SET q{side} = 0, i{side} = i{side} + 1 WHERE id = ?", (duel_id,))
        send_question(duel_id, user_id)
        return
    markup = types.InlineKeyboardMarkup()
    for i, track in enumerate(question['options']):
        markup.add(types.InlineKeyboardButton(short(_label(track), 45), callback_data=f"du_a_{duel_id}_{idx}_{i}"))
    caption = tl(lang, 'du_question', n=idx + 1, total=len(questions), sec=QUIZ_ROUND_SEC)
    try:
        sent = _send_clip(user_id, clip, caption, markup)
    except Exception as e:
        print(f"[ДУЭЛЬ ВОПРОС {user_id}] {e}")
        db(f"UPDATE duels SET q{side} = 0 WHERE id = ?", (duel_id,))
        return
    db(f"UPDATE duels SET q{side} = ?, m{side} = ? WHERE id = ?", (time.time(), sent.message_id, duel_id))
    timer = threading.Timer(QUIZ_ROUND_SEC + 1, _timeout, args=(duel_id, user_id, idx))
    timer.daemon = True
    timer.start()


def _show_result(user_id, message_id, answer, kind, lang):
    key = {'right': 'du_right', 'wrong': 'du_wrong', 'timeout': 'du_timeout'}[kind]
    try:
        bot.edit_message_caption(tl(lang, key, answer=h(_label(answer))), user_id, message_id, parse_mode='HTML',
                                 reply_markup=None)
    except Exception as e:
        print(f"[ДУЭЛЬ] не обновить подпись: {e}")


def _advance(duel_id, user_id):
    try:
        send_question(duel_id, user_id)
    except Exception as e:
        print(f"[ДУЭЛЬ ДАЛЬШЕ] {e}")
        report_error("Дуэль: следующий вопрос", e)


def _next_later(duel_id, user_id):
    timer = threading.Timer(NEXT_DELAY, _advance, args=(duel_id, user_id))
    timer.daemon = True
    timer.start()


def answer(user, duel_id, idx, option):
    """Ответ игрока. Возвращает текст всплывающей подсказки (или None)."""
    lang = get_lang(user.id)
    duel = _row(duel_id)
    side = _side(duel, user.id) if duel else None
    if not duel or side is None or duel['status'] != 'active':
        return tl(lang, 'qz_over')
    started = duel['q' + side]
    if duel['i' + side] != idx or started <= 0:
        return tl(lang, 'qz_already')
    if not db_write(f"UPDATE duels SET q{side} = 0 WHERE id = ? AND q{side} > 0 AND i{side} = ?", (duel_id, idx)):
        return tl(lang, 'qz_already')                         # то же нажатие уже обработано (или сработал таймер)
    elapsed = max(0.0, time.time() - started)
    question = json.loads(duel['data'])[idx]
    on_time = elapsed <= QUIZ_ROUND_SEC + 1
    correct = on_time and option == question['answer_idx']
    db(f"UPDATE duels SET s{side} = s{side} + ?, t{side} = t{side} + ?, i{side} = i{side} + 1 WHERE id = ?",
       (1 if correct else 0, min(elapsed, QUIZ_ROUND_SEC), duel_id))
    _show_result(user.id, duel['m' + side], question['options'][question['answer_idx']],
                 'right' if correct else ('wrong' if on_time else 'timeout'), lang)
    if correct:
        add_quiz_points(user.id, user.id, _display_name(user, lang), 1)
        try:
            bump(user.id, 'quiz_correct', user.id)
        except Exception as e:
            print(f"[ДУЭЛЬ ДОСТИЖЕНИЯ] {e}")
    _next_later(duel_id, user.id)
    return None


def _timeout(duel_id, user_id, idx):
    """Время на вопрос вышло: засчитываем неверный ответ и идём дальше."""
    duel = _row(duel_id)
    side = _side(duel, user_id) if duel else None
    if not duel or side is None or duel['status'] != 'active':
        return
    if duel['i' + side] != idx or duel['q' + side] <= 0 or time.time() - duel['q' + side] < QUIZ_ROUND_SEC - 1:
        return
    if not db_write(f"UPDATE duels SET q{side} = 0 WHERE id = ? AND q{side} > 0 AND i{side} = ?", (duel_id, idx)):
        return
    db(f"UPDATE duels SET t{side} = t{side} + ?, i{side} = i{side} + 1 WHERE id = ?", (QUIZ_ROUND_SEC, duel_id))
    question = json.loads(duel['data'])[idx]
    _show_result(user_id, duel['m' + side], question['options'][question['answer_idx']], 'timeout', get_lang(user_id))
    _next_later(duel_id, user_id)


def start_play(user, duel_id):
    """Кнопка «Играть». Возвращает текст всплывающей подсказки (или None)."""
    lang = get_lang(user.id)
    duel = _row(duel_id)
    side = _side(duel, user.id) if duel else None
    if not duel or side is None or duel['status'] != 'active':
        return tl(lang, 'du_gone')
    if duel['f' + side]:
        return tl(lang, 'du_finished')
    started = duel['q' + side]
    if started > 0:
        if time.time() - started > QUIZ_ROUND_SEC + 1:       # вопрос давно просрочен: закрываем, дальше пойдёт следующий
            _timeout(duel_id, user.id, duel['i' + side])
            return None
        return tl(lang, 'du_running')
    send_question(duel_id, user.id)
    return None


# =====================================================================
#  ИТОГИ
# =====================================================================
def _finish_player(duel_id, user_id):
    duel = _row(duel_id)
    side = _side(duel, user_id) if duel else None
    if side is None:
        return
    if not db_write(f"UPDATE duels SET f{side} = 1 WHERE id = ? AND f{side} = 0", (duel_id,)):
        return
    duel = _row(duel_id)
    other = _other(side)
    if duel['f' + other]:
        _conclude(duel_id)
        return
    lang = get_lang(user_id)
    _dm(user_id, tl(lang, 'du_wait_opp', score=duel['s' + side], total=_total(duel), time=_fmt_time(duel['t' + side]),
                    opp=h(duel['p' + other + '_name'])))


def _winner(duel):
    if duel['s1'] != duel['s2']:
        return duel['p1'] if duel['s1'] > duel['s2'] else duel['p2']
    if abs(duel['t1'] - duel['t2']) >= 0.5:
        return duel['p1'] if duel['t1'] < duel['t2'] else duel['p2']
    return None


def _conclude(duel_id, note=None):
    if not db_write("UPDATE duels SET status = 'done' WHERE id = ? AND status = 'active'", (duel_id,)):
        return
    duel = _row(duel_id)
    total, winner = _total(duel), _winner(duel)
    if winner:
        winner_name = duel['p1_name'] if winner == duel['p1'] else duel['p2_name']
        add_quiz_points(winner, winner, winner_name, BONUS_POINTS, win=0)
        add_counter(winner, 'duel_wins')
    for side in ('1', '2'):
        user_id, other = duel['p' + side], _other(side)
        lang = get_lang(user_id)
        head = 'du_result_draw' if winner is None else ('du_result_win' if winner == user_id else 'du_result_lose')
        text = tl(lang, 'du_result', head=tl(lang, head), me=h(duel['p' + side + '_name']), opp=h(duel['p' + other + '_name']),
                  my_score=duel['s' + side], opp_score=duel['s' + other], total=total,
                  my_time=_fmt_time(duel['t' + side]), opp_time=_fmt_time(duel['t' + other]))
        if winner == user_id:
            text += "\n\n" + tl(lang, 'du_bonus', pts=BONUS_POINTS)
        if note:
            text += "\n\n" + tl(lang, note)
        markup = types.InlineKeyboardMarkup()
        markup.row(types.InlineKeyboardButton(tl(lang, 'du_btn_rematch'), callback_data=f"du_re_{duel_id}"),
                   types.InlineKeyboardButton(tl(lang, 'qz_btn_top'), callback_data="qs_top"))
        _dm(user_id, text, markup)
    if winner:
        try:
            check_achievements(winner, winner)
        except Exception as e:
            print(f"[ДУЭЛЬ ДОСТИЖЕНИЯ] {e}")


def _force_finish(duel_id):
    """Дуэль висит слишком долго: недоигравшему считаем оставшиеся вопросы проигранными."""
    duel = _row(duel_id)
    if not duel or duel['status'] != 'active':
        return
    total = _total(duel)
    for side in ('1', '2'):
        if not duel['f' + side]:
            remaining = max(0, total - duel['i' + side])
            db(f"UPDATE duels SET f{side} = 1, q{side} = 0, t{side} = t{side} + ? WHERE id = ?",
               (remaining * QUIZ_ROUND_SEC, duel_id))
    _conclude(duel_id, note='du_expired_note')


def _do_rematch(user, duel_id, opponent_id):
    lang = get_lang(user.id)
    status = _dm(user.id, tl(lang, 'du_preparing'))
    try:
        new_id = create_duel(user, lang)
    except Exception as e:
        print(f"[ДУЭЛЬ РЕВАНШ] {e}")
        report_error("Дуэль: реванш", e, user_ctx(user))
        _rematched.discard(duel_id)
        if status:
            safe_edit(tl(lang, 'qz_fail'), user.id, status.message_id)
        return
    opp_lang = get_lang(opponent_id)
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton(tl(opp_lang, 'du_btn_accept'), callback_data=f"du_acc_{new_id}"))
    sent = _dm(opponent_id, tl(opp_lang, 'du_rematch_msg', name=h(_display_name(user, opp_lang)), n=DUEL_QUESTIONS,
                               sec=QUIZ_ROUND_SEC), markup)
    text = tl(lang, 'du_rematch_sent') if sent else tl(lang, 'du_unreachable')
    if status:
        safe_edit(text, user.id, status.message_id)


def rematch(user, duel_id):
    """Кнопка «Реванш». Возвращает текст всплывающей подсказки (или None)."""
    lang = get_lang(user.id)
    duel = _row(duel_id)
    side = _side(duel, user.id) if duel else None
    if not duel or side is None or duel['status'] != 'done':
        return tl(lang, 'du_gone')
    if duel_id in _rematched:
        return tl(lang, 'du_rematch_used')
    if _open_count(user.id) >= MAX_OPEN:
        return tl(lang, 'du_too_many')
    if len(_rematched) > 1000:
        _rematched.clear()
    _rematched.add(duel_id)
    opponent_id = duel['p2'] if side == '1' else duel['p1']
    threading.Thread(target=_do_rematch, args=(user, duel_id, opponent_id), daemon=True).start()
    return None


# =====================================================================
#  КНОПКИ, КОМАНДА, ИНЛАЙН
# =====================================================================
def handle_duel_callback(call, data):
    """Кнопки дуэлей (du_...). Сами отвечают на нажатие. True, если это наша кнопка."""
    if not data.startswith("du_") or call.message is None:
        return False
    user = call.from_user
    chat_id, message_id = call.message.chat.id, call.message.message_id
    lang = get_lang(user.id)

    def popup(text=None, alert=False):
        try:
            bot.answer_callback_query(call.id, text, show_alert=alert)
        except Exception:
            pass

    try:
        parts = data.split("_")
        action = parts[1] if len(parts) > 1 else ""
        if action == "new":
            popup()
            threading.Thread(target=new_duel, args=(chat_id, user), daemon=True).start()
        elif action == "go":
            popup(start_play(user, int(parts[2])))
        elif action == "a":
            popup(answer(user, int(parts[2]), int(parts[3]), int(parts[4])))
        elif action == "acc":
            popup()
            accept_duel_link(user, int(parts[2]), chat_id)
        elif action == "cancel":
            popup()
            if cancel_duel(user, int(parts[2])):
                safe_edit(tl(lang, 'du_cancelled'), chat_id, message_id)
        elif action == "re":
            popup(rematch(user, int(parts[2])))
        else:
            popup()
    except Exception as e:
        print(f"[ДУЭЛЬ КНОПКА] {data}: {e}")
        report_error("Дуэль: кнопка", e, user_ctx(user))
        popup()
    return True


@bot.message_handler(commands=['duel'])
def duel_command(message):
    user = message.from_user
    if user is None or not _addressed_to_me(message):
        return
    threading.Thread(target=new_duel, args=(message.chat.id, user), daemon=True).start()


@bot.inline_handler(lambda query: re.fullmatch(r"duel_\d+", (query.query or "").strip()) is not None)
def inline_duel(inline_query):
    """Человек нажал «Отправить вызов» и выбрал чат: туда уходит приглашение с кнопкой «Принять»."""
    try:
        duel_id = int(inline_query.query.strip().split("_")[1])
        duel = _row(duel_id)
        user_id = inline_query.from_user.id
        if not duel or duel['p1'] != user_id or duel['status'] != 'open':
            bot.answer_inline_query(inline_query.id, [], cache_time=1, is_personal=True)
            return
        lang = get_lang(user_id)
        result = types.InlineQueryResultArticle(
            id=f"duel{duel_id}", title=tl(lang, 'du_inline_title'), description=tl(lang, 'du_inline_desc', n=_total(duel)),
            input_message_content=types.InputTextMessageContent(
                message_text=tl(lang, 'du_inline_msg', name=h(duel['p1_name']), n=_total(duel), sec=QUIZ_ROUND_SEC),
                parse_mode='HTML'),
            reply_markup=_accept_markup(lang, duel_id))
        bot.answer_inline_query(inline_query.id, [result], cache_time=1, is_personal=True)
    except Exception as e:
        print(f"[ДУЭЛЬ ИНЛАЙН] {e}")


# =====================================================================
#  ФОНОВАЯ ПРОВЕРКА
# =====================================================================
def duel_tick():
    now = time.time()
    # просроченные вопросы: на случай перезапуска бота или потерянного таймера
    for duel_id, p1, p2, i1, i2, q1, q2 in db("SELECT id, p1, p2, i1, i2, q1, q2 FROM duels WHERE status = 'active'",
                                              fetch="all"):
        if q1 > 0 and now - q1 > QUIZ_ROUND_SEC + 3:
            _timeout(duel_id, p1, i1)
        if q2 > 0 and now - q2 > QUIZ_ROUND_SEC + 3:
            _timeout(duel_id, p2, i2)
    limit = now - DUEL_EXPIRE_HOURS * 3600
    for (duel_id,) in db("SELECT id FROM duels WHERE status = 'active' AND ts < ?", (limit,), "all"):
        _force_finish(duel_id)
    db("UPDATE duels SET status = 'expired' WHERE status = 'open' AND ts < ?", (limit,))
    db("DELETE FROM duels WHERE status NOT IN ('open', 'active') AND ts < ?", (now - 14 * 86400,))


def duel_scheduler():
    time.sleep(45)
    while True:
        try:
            duel_tick()
        except Exception as e:
            print(f"[ДУЭЛИ] {e}")
            report_error("Дуэли: проверка", e)
        time.sleep(30)
