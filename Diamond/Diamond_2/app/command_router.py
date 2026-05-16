"""Парсинг и валидация команд пользователя через Qwen + локальные правила."""

from __future__ import annotations

import json
import re
from typing import Any, Optional

from app.config import ALLOWED_ACTIONS, APP_WHITELIST_COMMANDS
from app.ollama_client import ask_qwen
from app.prompts import command_parser_prompt

DANGEROUS_KEYWORDS = {
    "delete",
    "remove",
    "rm",
    "format",
    "shutdown",
    "reboot",
    "powershell",
    "cmd",
    "regedit",
    "парол",
    "удал",
    "формат",
    "выключи пк",
    "отправь сообщение",
    "оплат",
    "куп",
}

TARGET_ALIASES = {
    "блокнот": "notepad",
    "notepad": "notepad",
    "калькулятор": "calculator",
    "calc": "calculator",
    "проводник": "explorer",
    "explorer": "explorer",
    "хром": "chrome",
    "chrome": "chrome",
    "вс код": "vscode",
    "vs code": "vscode",
    "vscode": "vscode",
    "телеграм": "telegram",
    "telegram": "telegram",
    "дискорд": "discord",
    "discord": "discord",
    "obsidian": "obsidian",
}


def _contains_dangerous_text(*parts: str) -> bool:
    text = " ".join(parts).lower()
    return any(keyword in text for keyword in DANGEROUS_KEYWORDS)


def _normalize_target(target: str) -> str:
    clean = target.strip().lower()
    if clean in TARGET_ALIASES:
        return TARGET_ALIASES[clean]
    return clean


def extract_json_block(model_text: str) -> Optional[dict[str, Any]]:
    """Извлекает JSON из ответа модели (включая markdown-блоки)."""
    if not model_text or not model_text.strip():
        return None

    raw = model_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, flags=re.S)
    if fence_match:
        raw = fence_match.group(1).strip()

    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        pass

    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None

    candidate = raw[start : end + 1]
    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def validate_command(
    command: dict[str, Any], source_text: str = ""
) -> tuple[bool, str, dict[str, Any]]:
    """Проверяет команду на безопасность и принадлежность белому списку."""
    action = str(command.get("action", "")).strip().lower()
    target = str(command.get("target", "")).strip()
    confidence_raw = command.get("confidence", 0.0)

    if _contains_dangerous_text(source_text, action, target):
        return False, "Я не выполняю опасные системные команды.", {}

    if action == "forbidden":
        return False, "Я не выполняю опасные системные команды.", {}

    if action not in ALLOWED_ACTIONS:
        return False, "Команда не разрешена.", {}

    normalized_target = _normalize_target(target)
    if action == "open_app" and normalized_target not in APP_WHITELIST_COMMANDS:
        return False, "Команда не разрешена.", {}

    try:
        confidence = float(confidence_raw)
    except (TypeError, ValueError):
        confidence = 0.0

    safe_command = {
        "action": action,
        "target": normalized_target,
        "confidence": max(0.0, min(confidence, 1.0)),
    }
    return True, "", safe_command


def heuristic_command_parse(user_text: str) -> Optional[dict[str, Any]]:
    """Резервный локальный разбор команды, если модель вернула не-JSON."""
    text = user_text.strip().lower()
    if not text:
        return None

    if _contains_dangerous_text(text):
        return {"action": "forbidden", "target": "", "confidence": 1.0}

    for phrase, target in (
        ("блокнот", "notepad"),
        ("notepad", "notepad"),
        ("калькулятор", "calculator"),
        ("проводник", "explorer"),
        ("хром", "chrome"),
        ("chrome", "chrome"),
        ("vscode", "vscode"),
        ("код", "vscode"),
        ("телеграм", "telegram"),
        ("дискорд", "discord"),
        ("obsidian", "obsidian"),
    ):
        if "открой" in text and phrase in text:
            return {"action": "open_app", "target": target, "confidence": 0.7}

    if text.startswith("http://") or text.startswith("https://"):
        return {"action": "open_url", "target": text, "confidence": 0.8}

    if "сохрани сессию" in text:
        return {"action": "save_session", "target": "", "confidence": 0.8}
    if "конспект" in text:
        return {"action": "summarize", "target": "", "confidence": 0.75}
    if "начать слуш" in text:
        return {"action": "start_listening", "target": "", "confidence": 0.75}
    if "останов" in text and "слуш" in text:
        return {"action": "stop_listening", "target": "", "confidence": 0.75}
    if "очист" in text:
        return {"action": "clear_session", "target": "", "confidence": 0.75}
    if "статус" in text:
        return {"action": "show_status", "target": "", "confidence": 0.75}
    if "создай замет" in text:
        return {"action": "create_note", "target": "", "confidence": 0.7}
    return None


def interpret_command_with_qwen(user_text: str) -> tuple[Optional[dict[str, Any]], str]:
    """
    Превращает текст пользователя в безопасную структурированную команду.

    Возвращает:
    - dict команды и пустую строку ошибки;
    - None и понятную ошибку.
    """
    clean = user_text.strip()
    if not clean:
        return None, "Пользователь ввёл пустую команду."

    if _contains_dangerous_text(clean):
        return None, "Я не выполняю опасные системные команды."

    model_reply = ask_qwen(command_parser_prompt(clean))
    parsed = extract_json_block(model_reply)

    if parsed is None:
        fallback = heuristic_command_parse(clean)
        if fallback is None:
            return None, "Qwen вернул не JSON. Команду не удалось распознать."
        valid, message, safe = validate_command(fallback, clean)
        if not valid:
            return None, message
        return safe, "Qwen вернул не JSON. Использовано локальное правило."

    valid, message, safe = validate_command(parsed, clean)
    if not valid:
        return None, message
    return safe, ""

