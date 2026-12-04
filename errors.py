"""Уведомления админу об ошибках."""
import threading
import time
import traceback

from config import ADMIN_ID, NOTIFY_ADMIN_ERRORS, VERSION, bot
from database import log_error
from helpers import h


err_lock = threading.Lock()


_err_seen = {}      # ключ ошибки -> [время последней отправки, сколько раз повторилась молча]


IGNORED_ERRORS = ("message is not modified", "bot was blocked", "query is too old", "message to edit not found",
                  "message can't be deleted", "user is deactivated", "chat not found", "message to delete not found",
                  "not enough rights", "have no rights", "was kicked", "bot can't initiate")


def report_error(where, exc, ctx=""):
    """Присылает админу описание ошибки. Одинаковые ошибки не чаще раза в 10 минут."""
    try:
        text = str(exc)
        if any(part in text for part in IGNORED_ERRORS):
            return
        try:
            log_error(where, f"{type(exc).__name__}: {text}")
        except Exception as e:
            print(f"[ЖУРНАЛ ОШИБОК] {e}")
        if not NOTIFY_ADMIN_ERRORS:
            return
        key = f"{where}|{type(exc).__name__}|{text[:100]}"
        now = time.time()
        with err_lock:
            record = _err_seen.get(key)
            if record and now - record[0] < 600:
                record[1] += 1
                return
            repeats = record[1] if record else 0
            _err_seen[key] = [now, 0]
            if len(_err_seen) > 200:
                for old in sorted(_err_seen, key=lambda k: _err_seen[k][0])[:100]:
                    _err_seen.pop(old, None)
        tb = ""
        if getattr(exc, '__traceback__', None):
            tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))[-700:]
        body = f"{type(exc).__name__}: {text[:400]}"
        message = (f"🚨 <b>Ошибка бота</b> (v{VERSION})\n📍 {h(where)}\n"
                   + (f"{h(ctx)}\n" if ctx else "")
                   + f"<pre>{h(body)}</pre>"
                   + (f"\n<pre>{h(tb)}</pre>" if tb else "")
                   + (f"\n🔁 Такая же ошибка была ещё {repeats} раз за это время" if repeats else ""))
        bot.send_message(ADMIN_ID, message[:4000], parse_mode='HTML')
    except Exception as e:
        print(f"[REPORT_ERROR] {e}")


class AdminExceptionHandler:
    """Ловит всё, что не поймали обработчики, и сообщает админу."""
    def handle(self, exception):
        print(f"[НЕОБРАБОТАННАЯ ОШИБКА] {exception}", flush=True)
        report_error("Необработанная ошибка в обработчике", exception)
        return True


def user_ctx(user, extra=""):
    if user is None:
        return extra
    name = f"@{user.username}" if getattr(user, 'username', None) else f"id {user.id}"
    return f"👤 {name} ({user.id})" + (f"\n{extra}" if extra else "")
