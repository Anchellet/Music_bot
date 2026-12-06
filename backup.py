"""Резервные копии базы: по расписанию админу в бота, автовосстановление и ручное восстановление."""
import glob
import gzip
import os
import shutil
import sqlite3
import tempfile
import time

from config import ADMIN_ID, BACKUP_DIR, BACKUP_EVERY_HOURS, BACKUP_KEEP, DB_FILE, VERSION, bot
from database import backup_db_copy, init_db, reset_caches
from errors import report_error

BACKUP_PREFIX = "musicbot_backup_"
pending_restore = {}        # admin_id -> (file_id, имя файла)


def make_backup_file():
    """Делает сжатую копию базы в папке бэкапов и удаляет старые. Возвращает путь."""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    raw = backup_db_copy()
    name = f"{BACKUP_PREFIX}{time.strftime('%Y%m%d_%H%M%S')}.db.gz"      # с секундами: два запуска подряд не затирают файл друг друга
    path = os.path.join(BACKUP_DIR, name)
    with open(raw, "rb") as src, gzip.open(path, "wb", compresslevel=6) as dst:
        shutil.copyfileobj(src, dst)
    os.remove(raw)
    old = sorted(glob.glob(os.path.join(BACKUP_DIR, f"{BACKUP_PREFIX}*.db.gz")))
    for extra in old[:-BACKUP_KEEP]:
        try:
            os.remove(extra)
        except OSError:
            pass
    return path


def send_backup(note="по расписанию"):
    """Присылает копию админу и закрепляет её: по закрепу бот сам найдёт копию после потери базы."""
    empty = db_is_empty()
    if empty and note == "по расписанию":
        return None      # пустую базу не отправляем: она не должна затереть закреплённую хорошую копию
    path = make_backup_file()
    size_mb = os.path.getsize(path) / 1024 / 1024
    caption = (f"💾 Копия базы v{VERSION} ({note}, {size_mb:.1f} МБ).\n"
               + ("⚠️ База пустая, поэтому копия НЕ закреплена: прежний закреп остаётся." if empty
                  else "Закреплена: по ней бот восстановится сам, если база пропадёт."))
    try:
        with open(path, "rb") as f:
            sent = bot.send_document(ADMIN_ID, f, caption=caption, visible_file_name=os.path.basename(path))
    except Exception:
        try:
            os.remove(path)          # неудачная отправка не считается резервной копией: планировщик повторит позже
        except OSError:
            pass
        raise
    if not empty:
        try:
            bot.pin_chat_message(ADMIN_ID, sent.message_id, disable_notification=True)
        except Exception as e:
            print(f"[БЭКАП] не удалось закрепить: {e}")
    return path


def last_backup_age():
    files = glob.glob(os.path.join(BACKUP_DIR, f"{BACKUP_PREFIX}*.db.gz"))
    if not files:
        return float("inf")
    return time.time() - max(os.path.getmtime(f) for f in files)


def backup_scheduler():
    time.sleep(300)
    while True:
        try:
            if last_backup_age() >= BACKUP_EVERY_HOURS * 3600:
                send_backup()
        except Exception as e:
            print(f"[БЭКАП] {e}")
            report_error("Резервная копия базы", e)
        time.sleep(1800)


def _validate_and_restore(raw):
    """Проверяет присланную копию и переносит её данные в рабочую базу. Возвращает число пользователей."""
    data = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
    tmp = tempfile.mktemp(suffix=".db")
    with open(tmp, "wb") as f:
        f.write(data)
    src = sqlite3.connect(tmp)
    try:
        if src.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("файл базы повреждён")
        if not src.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'users'").fetchone():
            raise ValueError("в файле нет таблицы users: это не копия базы бота")
        dst = sqlite3.connect(DB_FILE)
        try:
            src.backup(dst)
        finally:
            dst.close()
        users = src.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    finally:
        src.close()
        os.remove(tmp)
    init_db()                       # добавит таблицы, которых не было в старой копии
    reset_caches()                  # кэши в памяти относились к прежней базе
    return users


def db_is_empty():
    if not os.path.exists(DB_FILE):
        return True
    try:
        conn = sqlite3.connect(DB_FILE)
        try:
            return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        finally:
            conn.close()
    except sqlite3.Error:
        return True


def auto_restore_if_empty():
    """При пустой базе берёт закреплённую у админа копию и восстанавливает из неё."""
    try:
        if not db_is_empty():
            return False
        doc = getattr(bot.get_chat(ADMIN_ID).pinned_message, "document", None)
        if not doc or not (doc.file_name or "").startswith(BACKUP_PREFIX):
            return False
        raw = bot.download_file(bot.get_file(doc.file_id).file_path)
        users = _validate_and_restore(raw)
        bot.send_message(ADMIN_ID, f"♻️ База была пустой. Восстановил её из закреплённой копии ({doc.file_name}): "
                                   f"пользователей {users}.")
        return True
    except Exception as e:
        print(f"[АВТОВОССТАНОВЛЕНИЕ] {e}")
        try:
            bot.send_message(ADMIN_ID, f"⚠️ База пустая, а восстановить из закреплённой копии не вышло: {e}")
        except Exception:
            pass
        return False


def restore_from_file_id(file_id):
    raw = bot.download_file(bot.get_file(file_id).file_path)
    # на всякий случай сохраняем то, что было в базе до замены
    os.makedirs(BACKUP_DIR, exist_ok=True)
    try:
        shutil.copyfile(backup_db_copy(), os.path.join(BACKUP_DIR, f"before_restore_{time.strftime('%Y%m%d_%H%M%S')}.db"))
    except Exception as e:
        print(f"[ВОССТАНОВЛЕНИЕ] копия перед заменой: {e}")
    return _validate_and_restore(raw)


def handle_restore_callback(call, data):
    """Подтверждение восстановления базы (только админ). True, если кнопка из этого модуля."""
    if data not in ("rst_yes", "rst_no"):
        return False
    if call.from_user.id != ADMIN_ID:
        return True
    from helpers import safe_edit
    chat_id, message_id = call.message.chat.id, call.message.message_id
    item = pending_restore.pop(ADMIN_ID, None)
    if data == "rst_no" or not item:
        safe_edit("↩️ Восстановление отменено.", chat_id, message_id)
        return True
    try:
        users = restore_from_file_id(item[0])
        safe_edit(f"♻️ Готово: база восстановлена из «{item[1]}». Пользователей: {users}.\n"
                  f"Прежняя база сохранена в папке backups (файл before_restore_*).", chat_id, message_id)
    except Exception as e:
        report_error("Восстановление базы", e)
        safe_edit(f"⚠️ Не получилось восстановить базу: {e}", chat_id, message_id)
    return True
