"""Локальное хранение заметок, сессий, транскриптов и настроек."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from app.config import (
    DATA_DIR,
    LOGS_DIR,
    NOTES_DIR,
    SESSIONS_DIR,
    SETTINGS_DEFAULT,
    SETTINGS_FILE,
    TRANSCRIPTS_DIR,
    VOSK_MODEL_DIR,
)
from app.logger import log_error


def _timestamp() -> str:
    """Генерирует метку времени для имени файла."""
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def ensure_project_structure() -> tuple[bool, str]:
    """Создаёт обязательные папки и файл настроек при первом запуске."""
    try:
        for path in (
            DATA_DIR,
            NOTES_DIR,
            SESSIONS_DIR,
            TRANSCRIPTS_DIR,
            LOGS_DIR,
            VOSK_MODEL_DIR,
        ):
            path.mkdir(parents=True, exist_ok=True)

        if not SETTINGS_FILE.exists():
            SETTINGS_FILE.write_text(
                json.dumps(SETTINGS_DEFAULT, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        return True, "Структура проекта готова."
    except Exception as exc:
        log_error("Ошибка создания структуры проекта", exc)
        return False, f"Не удалось подготовить папки проекта: {exc}"


def _write_text(path: Path, text: str) -> tuple[bool, str]:
    """Безопасно пишет текст в файл."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return True, str(path)
    except Exception as exc:
        log_error(f"Ошибка записи файла: {path}", exc)
        return False, f"Не удалось сохранить файл: {exc}"


def save_note(text: str) -> tuple[bool, str]:
    """Сохраняет заметку в TXT."""
    clean = text.strip()
    if not clean:
        return False, "Пустой текст заметки."
    filename = NOTES_DIR / f"note_{_timestamp()}.txt"
    return _write_text(filename, clean)


def save_transcript(text: str) -> tuple[bool, str]:
    """Сохраняет транскрипт текущей сессии в TXT."""
    clean = text.strip()
    if not clean:
        return False, "Пустой текст транскрипта."
    filename = TRANSCRIPTS_DIR / f"transcript_{_timestamp()}.txt"
    return _write_text(filename, clean)


def save_session(session_data: dict[str, Any]) -> tuple[bool, str]:
    """Сохраняет сессию в JSON."""
    filename = SESSIONS_DIR / f"session_{_timestamp()}.json"
    try:
        filename.parent.mkdir(parents=True, exist_ok=True)
        filename.write_text(
            json.dumps(session_data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return True, str(filename)
    except Exception as exc:
        log_error("Ошибка сохранения сессии", exc)
        return False, f"Не удалось сохранить сессию: {exc}"


def load_settings() -> dict[str, Any]:
    """Загружает settings.json; при ошибке возвращает значения по умолчанию."""
    ok, _ = ensure_project_structure()
    if not ok:
        return dict(SETTINGS_DEFAULT)

    try:
        if not SETTINGS_FILE.exists():
            return dict(SETTINGS_DEFAULT)

        raw = SETTINGS_FILE.read_text(encoding="utf-8").strip()
        if not raw:
            return dict(SETTINGS_DEFAULT)

        loaded = json.loads(raw)
        if not isinstance(loaded, dict):
            return dict(SETTINGS_DEFAULT)

        merged = dict(SETTINGS_DEFAULT)
        merged.update(loaded)
        return merged
    except Exception as exc:
        log_error("Ошибка загрузки настроек", exc)
        return dict(SETTINGS_DEFAULT)


def save_settings(settings: dict[str, Any]) -> tuple[bool, str]:
    """Сохраняет settings.json."""
    try:
        SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(
            json.dumps(settings, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return True, str(SETTINGS_FILE)
    except Exception as exc:
        log_error("Ошибка сохранения настроек", exc)
        return False, f"Не удалось сохранить settings.json: {exc}"

