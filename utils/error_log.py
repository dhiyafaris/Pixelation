"""
Error log and bug reports.

Every uncaught error (Tk callbacks, worker threads, startup) is written to
pixelation.log next to settings.json, so problems in the packaged app, which
has no console, aren't lost. The log is trimmed when it gets big.

A bug report opens a new GitHub issue with the app version and system filled
in. The log itself is never sent anywhere: it can contain file paths, so the
user decides what to paste.
"""
import datetime
import os
import platform
import sys
import threading
import traceback
import urllib.parse

from utils import app_config
from utils import version as version_info

LOG_FILENAME = "pixelation.log"
MAX_LOG_BYTES = 512 * 1024   # trim to the newest half once the log passes this
_lock = threading.Lock()


def log_path():
    return os.path.join(app_config.config_dir(), LOG_FILENAME)


def system_summary():
    """'Windows 11 (AMD64), Python 3.12.8': safe to share, no personal data."""
    system = platform.system() or sys.platform
    release = platform.release()
    machine = platform.machine()
    name = f"{system} {release}".strip()
    if machine:
        name += f" ({machine})"
    return f"{name}, Python {platform.python_version()}"


def _trim(path):
    try:
        if os.path.getsize(path) <= MAX_LOG_BYTES:
            return
        with open(path, "rb") as handle:
            handle.seek(-MAX_LOG_BYTES // 2, os.SEEK_END)
            tail = handle.read()
        # Start at a full entry, not halfway through one.
        start = tail.find(b"\n=== ")
        with open(path, "wb") as handle:
            handle.write(tail[start + 1:] if start >= 0 else tail)
    except OSError:
        pass


def write(message, where="error"):
    """Append one entry to the log. Never raises: logging must not crash the app."""
    stamp = datetime.datetime.now().isoformat(timespec="seconds")
    entry = (f"=== {stamp} | {where} | Pixelation {version_info.APP_VERSION} | {system_summary()}\n"
             f"{message.rstrip()}\n\n")
    path = log_path()
    with _lock:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "a", encoding="utf-8") as handle:
                handle.write(entry)
            _trim(path)
        except OSError:
            pass
    if sys.stderr is not None:   # None in the packaged app (no console)
        try:
            sys.stderr.write(entry)
        except (OSError, ValueError):
            pass


def write_exception(exc_type, exc_value, exc_tb, where="error"):
    write("".join(traceback.format_exception(exc_type, exc_value, exc_tb)), where)


def install():
    """Log errors from the main thread and from worker threads."""
    def main_hook(exc_type, exc_value, exc_tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        write_exception(exc_type, exc_value, exc_tb, "crash")

    def thread_hook(args):
        if args.exc_type is SystemExit:
            return
        name = args.thread.name if args.thread is not None else "thread"
        write_exception(args.exc_type, args.exc_value, args.exc_traceback, f"thread {name}")

    sys.excepthook = main_hook
    threading.excepthook = thread_hook


def bug_report_url():
    """A new-issue link with the bug form and the version and system filled in."""
    query = urllib.parse.urlencode({
        "template": "bug_report.yml",
        "labels": "bug",
        "version": version_info.APP_VERSION,
        "system": system_summary(),
    })
    return f"{version_info.GITHUB_URL}/issues/new?{query}"
