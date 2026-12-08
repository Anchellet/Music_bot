"""Инлайн-режим (@бот название в любом чате)."""
import re
import threading

from telebot import types

from config import CAPTION, INLINE_RESULTS, bot, inline_entries
from database import db, pl_row
from downloads import inline_loading_markup, remember_inline_entry, run_inline_download, safe_edit_inline
from helpers import clean_metadata, format_duration, h, short
from sources import search_tracks


def build_inline_article(entry):
    title, performer = clean_metadata(entry['title'], entry['uploader'])
    content = types.InputTextMessageContent(
        message_text=f"⏳ <b>Загрузка…</b>\n🎵 <b>{h(performer)} — {h(title)}</b>", parse_mode='HTML')
    kwargs = dict(id=entry['key'], title=short(f"{performer} — {title}", 60),
                  description=f"⏱ {format_duration(entry['duration'])} · нажми, чтобы отправить в чат",
                  input_message_content=content, reply_markup=inline_loading_markup())
    if entry.get('thumb'):
        try:
            return types.InlineQueryResultArticle(**kwargs, thumbnail_url=entry['thumb'])
        except TypeError:  # старая версия библиотеки
            return types.InlineQueryResultArticle(**kwargs, thumb_url=entry['thumb'])
    return types.InlineQueryResultArticle(**kwargs)


@bot.inline_handler(lambda query: re.fullmatch(r"t\d+", query.query.strip()) is not None)
def share_playlist_track(inline_query):
    """Кнопка «📨» в плейлисте: человек выбирает чат, и трек уходит туда от его имени."""
    try:
        track_id = int(inline_query.query.strip()[1:])
        row = db("SELECT file_id, title, performer, playlist_id FROM playlist_tracks WHERE id = ?", (track_id,), "one")
        pl = pl_row(row[3]) if row else None
        # личный плейлист показываем только владельцу; трек из общего плейлиста группы может отправить любой участник
        if not row or not pl or (pl['chat_id'] is None and pl['owner_id'] != inline_query.from_user.id):
            bot.answer_inline_query(inline_query.id, [], cache_time=1, is_personal=True)
            return
        result = types.InlineQueryResultCachedAudio(id=f"pt{track_id}", audio_file_id=row[0], caption=CAPTION)
        bot.answer_inline_query(inline_query.id, [result], cache_time=1, is_personal=True)
    except Exception as e:
        print(f"[ИНЛАЙН ОТПРАВКА ТРЕКА] {e}")


@bot.inline_handler(lambda query: len(query.query.strip()) > 2)
def query_text(inline_query):
    try:
        query = inline_query.query.strip()[:100]
        entries = search_tracks(query.replace('-', ' ').strip())[:INLINE_RESULTS]
        if not entries:
            nothing = types.InlineQueryResultArticle(
                id='none', title="😕 Ничего не нашёл", description="Попробуй изменить запрос",
                input_message_content=types.InputTextMessageContent(
                    message_text=f"😕 По запросу «{h(query)}» ничего не нашлось.", parse_mode='HTML'))
            bot.answer_inline_query(inline_query.id, [nothing], cache_time=5)
            return
        for entry in entries:
            remember_inline_entry(entry)
        bot.answer_inline_query(inline_query.id, [build_inline_article(e) for e in entries],
                                cache_time=120, is_personal=False)
    except Exception as e:
        print(f"[ИНЛАЙН] {e}")


@bot.chosen_inline_handler(func=lambda chosen: True)
def chosen_inline(chosen):
    """Человек выбрал трек в инлайн-окне: качаем и заменяем сообщение «Загрузка…» самим треком."""
    if (chosen.result_id or "").startswith("duel"):
        return                      # вызов на дуэль: сообщение уже готово, трогать его не нужно
    inline_id = chosen.inline_message_id
    if not inline_id:
        print("[ИНЛАЙН] нет inline_message_id: в @BotFather включи /setinlinefeedback (Enabled / 100%)")
        return
    entry = inline_entries.get(chosen.result_id)
    if not entry:
        safe_edit_inline("⌛ Результат устарел. Начни поиск заново.", inline_id)
        return
    threading.Thread(target=run_inline_download, args=(chosen.from_user, inline_id, entry), daemon=True).start()

