"""Клиент для локального Ollama API."""

from __future__ import annotations

import json

import requests

from app.config import MAX_CONTEXT_CHARS, MODEL_NAME, OLLAMA_TIMEOUT_SEC, OLLAMA_URL
from app.logger import log_error
from app import prompts


def _trim_text(text: str) -> str:
    """Ограничивает размер текста для запроса к модели."""
    clean = text.strip()
    if len(clean) <= MAX_CONTEXT_CHARS:
        return clean
    return clean[-MAX_CONTEXT_CHARS:]


def _extract_error_message(response: requests.Response) -> str:
    """Пытается извлечь читаемую ошибку Ollama из ответа."""
    try:
        payload = response.json()
        if isinstance(payload, dict):
            err = payload.get("error")
            if isinstance(err, str) and err.strip():
                return err.strip()
    except Exception:
        pass
    return response.text.strip() or f"HTTP {response.status_code}"


def ask_qwen(prompt: str) -> str:
    """
    Отправляет запрос в Ollama и возвращает текст ответа.

    Обрабатывает:
    - недоступность Ollama,
    - таймауты,
    - отсутствие модели,
    - пустой ответ,
    - неправильный JSON.
    """
    clean_prompt = prompt.strip()
    if not clean_prompt:
        return "Пустой prompt для модели."

    payload = {
        "model": MODEL_NAME,
        "prompt": clean_prompt,
        "stream": False,
    }

    try:
        response = requests.post(
            OLLAMA_URL,
            json=payload,
            timeout=OLLAMA_TIMEOUT_SEC,
        )
    except requests.exceptions.ConnectionError:
        return (
            "Ollama не запущена или недоступна на localhost:11434. "
            "Запусти Ollama и проверь командой: ollama serve"
        )
    except requests.exceptions.Timeout:
        return "Превышен таймаут запроса к Ollama. Попробуй сократить текст."
    except requests.RequestException as exc:
        log_error("Ошибка запроса к Ollama", exc)
        return f"Ошибка подключения к Ollama: {exc}"

    if response.status_code >= 400:
        message = _extract_error_message(response)
        lower = message.lower()
        if "model" in lower and "not found" in lower:
            return (
                f"Модель {MODEL_NAME} не установлена. "
                f"Выполни команду: ollama pull {MODEL_NAME}"
            )
        if "pull" in lower and MODEL_NAME in lower:
            return (
                f"Модель {MODEL_NAME} не установлена. "
                f"Выполни команду: ollama pull {MODEL_NAME}"
            )
        return f"Ошибка Ollama: {message}"

    try:
        data = response.json()
    except json.JSONDecodeError:
        return "Ollama вернула некорректный JSON-ответ."

    if not isinstance(data, dict):
        return "Ollama вернула неожиданный формат ответа."

    result = data.get("response")
    if not isinstance(result, str):
        return "Ollama не вернула текстовый ответ."

    answer = result.strip()
    if not answer:
        return "Ollama вернула пустой ответ."
    return answer


def _prepare_text(text: str) -> str:
    """Проверяет и подготавливает текст перед AI-функциями."""
    clean = text.strip()
    if not clean:
        return ""
    return _trim_text(clean)


def summarize_session(text: str) -> str:
    checked = _prepare_text(text)
    if not checked:
        return "Пустой текст для конспекта."
    return ask_qwen(prompts.summarize_prompt(checked))


def generate_questions(text: str) -> str:
    checked = _prepare_text(text)
    if not checked:
        return "Пустой текст для генерации вопросов."
    return ask_qwen(prompts.questions_prompt(checked))


def answer_from_context(text: str, user_question: str) -> str:
    checked = _prepare_text(text)
    if not checked:
        return "Пустой текст контекста."
    if not user_question.strip():
        return "Пустой вопрос пользователя."
    return ask_qwen(prompts.answer_prompt(checked, user_question.strip()))


def explain_simple(text: str) -> str:
    checked = _prepare_text(text)
    if not checked:
        return "Пустой текст для объяснения."
    return ask_qwen(prompts.explain_simple_prompt(checked))


def extract_action_items(text: str) -> str:
    checked = _prepare_text(text)
    if not checked:
        return "Пустой текст для выделения задач."
    return ask_qwen(prompts.action_items_prompt(checked))


def make_study_test(text: str) -> str:
    checked = _prepare_text(text)
    if not checked:
        return "Пустой текст для мини-теста."
    return ask_qwen(prompts.study_test_prompt(checked))


def improve_notes(text: str) -> str:
    checked = _prepare_text(text)
    if not checked:
        return "Пустой текст для улучшения заметок."
    return ask_qwen(prompts.improve_notes_prompt(checked))
