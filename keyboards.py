"""Клавиатуры и экран профиля."""
from telebot import types

from achievements import ACHIEVEMENTS, streaks
from database import count_favorites, db, get_join_date, get_lang, get_stats, user_playlists
from helpers import h
from texts import DEFAULT_LANG, LANGS, LANG_ORDER, tl


def get_main_menu(user_id=None):
    lang = get_lang(user_id) if user_id else DEFAULT_LANG
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2,
                                       input_field_placeholder=tl(lang, 'm_placeholder'))
    # сверху то, чем пользуются чаще всего, снизу редкое и служебное
    # Primary actions first; related actions share rows for quick scanning.
    markup.add(types.KeyboardButton(tl(lang, 'm_search')), types.KeyboardButton(tl(lang, 'm_shazam')))
    markup.add(types.KeyboardButton(tl(lang, 'm_playlists')), types.KeyboardButton(tl(lang, 'm_suggest')))
    markup.add(types.KeyboardButton(tl(lang, 'm_quiz')), types.KeyboardButton(tl(lang, 'm_profile')))
    markup.add(types.KeyboardButton(tl(lang, 'm_more')))
    return markup


def get_more_menu(user_id=None):
    lang = get_lang(user_id) if user_id else DEFAULT_LANG
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(types.KeyboardButton(tl(lang, 'm_top')), types.KeyboardButton(tl(lang, 'm_edit')))
    markup.add(types.KeyboardButton(tl(lang, 'm_help')))
    markup.add(types.KeyboardButton(tl(lang, 'm_menu')))
    return markup


def get_track_edit_menu(user_id, msg_id, group=False):
    lang = get_lang(user_id)
    markup = types.InlineKeyboardMarkup(row_width=3)
    # 1) сохранить, 2) узнать больше, 3) отредактировать, 4) назад
    markup.add(
        types.InlineKeyboardButton(tl(lang, 'b_fav'), callback_data=f"fav_track_{user_id}_{msg_id}"),
        types.InlineKeyboardButton(tl(lang, 'b_playlist'), callback_data=f"pladd_{user_id}_{msg_id}"),
    )
    markup.add(
        types.InlineKeyboardButton(tl(lang, 'b_lyrics'), callback_data=f"lyrics_{user_id}_{msg_id}"),
        types.InlineKeyboardButton(tl(lang, 'b_about'), callback_data=f"about_{user_id}_{msg_id}"),
    )
    markup.add(types.InlineKeyboardButton(tl(lang, 'b_similar'), callback_data=f"sim_{user_id}_{msg_id}"))
    markup.add(
        types.InlineKeyboardButton(tl(lang, 'b_title'), callback_data=f"ed_title_{user_id}_{msg_id}"),
        types.InlineKeyboardButton(tl(lang, 'b_artist'), callback_data=f"ed_artist_{user_id}_{msg_id}"),
        types.InlineKeyboardButton(tl(lang, 'b_cover'), callback_data=f"ed_cover_{user_id}_{msg_id}"),
    )
    if group:
        markup.add(types.InlineKeyboardButton(tl(lang, 'b_group_playlist'), callback_data=f"gpladd_{user_id}_{msg_id}"))
    markup.add(types.InlineKeyboardButton(tl(lang, 'b_back'), callback_data=f"back_search_{user_id}"))
    return markup


def profile_view(user_id):
    lang = get_lang(user_id)
    achieved = db("SELECT COUNT(*) FROM achievements WHERE user_id = ?", (user_id,), "one")[0]
    text = tl(lang, 'profile', uid=user_id, since=h(get_join_date(user_id)), tracks=get_stats(user_id),
              favs=count_favorites(user_id), pls=len(user_playlists(user_id)),
              ach=achieved, ach_total=len(ACHIEVEMENTS), streak=streaks(user_id)[0])
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(types.InlineKeyboardButton(tl(lang, 'p_history'), callback_data="history"),
               types.InlineKeyboardButton(f"{tl(lang, 'p_favs')} ({count_favorites(user_id)})", callback_data="fv_open_0_0"))
    markup.add(types.InlineKeyboardButton(f"{tl(lang, 'm_playlists')} ({len(user_playlists(user_id))})", callback_data="pl_list"),
               types.InlineKeyboardButton(f"{tl(lang, 'p_ach')} ({achieved}/{len(ACHIEVEMENTS)})", callback_data="ach"))
    markup.add(types.InlineKeyboardButton(tl(lang, 'p_subs'), callback_data="subs"),
               types.InlineKeyboardButton(tl(lang, 'p_lang'), callback_data="lang_menu"))
    markup.add(types.InlineKeyboardButton(tl(lang, 'p_recap'), callback_data="rc_show_w"),
               types.InlineKeyboardButton(tl(lang, 'qz_btn_duel'), callback_data="du_new"))
    markup.add(types.InlineKeyboardButton(tl(lang, 'p_stats_card'), callback_data="profile_card"),
               types.InlineKeyboardButton(tl(lang, 'p_card_theme'), callback_data="profile_card_theme"))
    return text, markup


def back_to_profile_markup(extra=None, user_id=None):
    lang = get_lang(user_id) if user_id else DEFAULT_LANG
    markup = types.InlineKeyboardMarkup(row_width=2)
    row = ([extra] if extra else []) + [types.InlineKeyboardButton(tl(lang, 'back'), callback_data="profile_back")]
    markup.add(*row)
    return markup


def lang_markup():
    markup = types.InlineKeyboardMarkup(row_width=1)
    for code in LANG_ORDER:
        markup.add(types.InlineKeyboardButton(LANGS[code], callback_data=f"setlang_{code}"))
    return markup
