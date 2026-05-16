"""Безопасное выполнение разрешённых действий."""

from __future__ import annotations

import re
import shutil
import subprocess
import webbrowser
from typing import Any, Callable, Optional

from app.config import ALLOWED_ACTIONS, APP_WHITELIST_COMMANDS
from app.logger import log_error
from app.storage import save_note

DANGEROUS_TOKENS = {
    "cmd",
    "powershell",
    "shutdown",
    "format",
    "del ",
    " rm ",
    "remove",
    "regedit",
}

URL_PATTERN = re.compile(r"^https?://", flags=re.I)


def _contains_dangerous_value(value: str) -> bool:
    lower = f" {value.lower()} "
    return any(token in lower for token in DANGEROUS_TOKENS)


def _open_app(target: str) -> str:
    app = target.strip().lower()
    command = APP_WHITELIST_COMMANDS.get(app)
    if not command:
        return "Команда не разрешена."

    if _contains_dangerous_value(command):
        return "Я не выполняю опасные системные команды."

    # Проверяем доступность команды запуска (кроме shell-команды `start`).
    cmd_head = command.split()[0]
    if cmd_head.lower() != "start" and shutil.which(cmd_head) is None:
        return f"Не удалось найти путь запуска для приложения: {app}."

    try:
        subprocess.Popen(command, shell=True)
        return f"Открываю приложение: {app}."
    except FileNotFoundError:
        return f"Не удалось найти путь запуска для приложения: {app}."
    except Exception as exc:
        log_error(f"Ошибка открытия приложения: {app}", exc)
        return f"Не удалось открыть приложение: {app}."


def _open_url(target: str) -> str:
    url = target.strip()
    if not url:
        return "Не указан URL."
    if _contains_dangerous_value(url):
        return "Я не выполняю опасные системные команды."
    if not URL_PATTERN.search(url):
        url = f"https://{url}"

    try:
        opened = webbrowser.open(url, new=2)
        if not opened:
            return "Не удалось открыть URL в браузере."
        return f"Открываю URL: {url}"
    except Exception as exc:
        log_error(f"Ошибка открытия URL: {url}", exc)
        return "Не удалось открыть URL."


def _create_note(target: str, session_text: str) -> str:
    note_text = target.strip() or session_text.strip()
    if not note_text:
        return "Нет текста для заметки."
    ok, message = save_note(note_text)
    if not ok:
        return message
    return f"Заметка сохранена: {message}"


def execute_action(
    command: dict[str, Any],
    callbacks: Optional[dict[str, Callable[[], str]]] = None,
    session_text: str = "",
) -> str:
    """Выполняет только строго разрешённые действия."""
    callbacks = callbacks or {}

    action = str(command.get("action", "")).strip().lower()
    target = str(command.get("target", "")).strip()

    if action not in ALLOWED_ACTIONS:
        return "Команда не разрешена."

    if _contains_dangerous_value(f"{action} {target}"):
        return "Я не выполняю опасные системные команды."

    if action == "open_app":
        return _open_app(target)

    if action == "open_url":
        return _open_url(target)

    if action == "create_note":
        return _create_note(target, session_text=session_text)

    callback = callbacks.get(action)
    if callback is None:
        return "Команда поддерживается, но обработчик не настроен."

    try:
        return callback()
    except Exception as exc:
        log_error(f"Ошибка callback для действия: {action}", exc)
        return f"Ошибка выполнения действия: {action}"
