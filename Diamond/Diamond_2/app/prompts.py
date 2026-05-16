"""Шаблоны промптов для работы с локальной моделью Qwen."""

from __future__ import annotations


BASE_TEXT_RULE = (
    "Отвечай только на основе предоставленного текста. "
    "Если данных недостаточно, скажи: 'В тексте недостаточно данных'. "
    "Не выдумывай факты."
)


def summarize_prompt(text: str) -> str:
    return (
        f"{BASE_TEXT_RULE}\n\n"
        "Сделай краткий конспект текста по пунктам.\n\n"
        f"Текст:\n{text}"
    )


def questions_prompt(text: str) -> str:
    return (
        f"{BASE_TEXT_RULE}\n\n"
        "Сформируй список вопросов по теме текста.\n\n"
        f"Текст:\n{text}"
    )


def answer_prompt(text: str, user_question: str) -> str:
    return (
        f"{BASE_TEXT_RULE}\n\n"
        f"Вопрос пользователя: {user_question}\n\n"
        f"Текст:\n{text}"
    )


def explain_simple_prompt(text: str) -> str:
    return (
        f"{BASE_TEXT_RULE}\n\n"
        "Объясни содержание текста максимально простыми словами.\n\n"
        f"Текст:\n{text}"
    )


def action_items_prompt(text: str) -> str:
    return (
        f"{BASE_TEXT_RULE}\n\n"
        "Выдели:\n"
        "1) задачи,\n"
        "2) решения,\n"
        "3) дедлайны,\n"
        "4) следующие шаги.\n\n"
        f"Текст:\n{text}"
    )


def study_test_prompt(text: str) -> str:
    return (
        f"{BASE_TEXT_RULE}\n\n"
        "Сделай мини-тест из 5 вопросов с короткими ответами.\n\n"
        f"Текст:\n{text}"
    )


def improve_notes_prompt(text: str) -> str:
    return (
        f"{BASE_TEXT_RULE}\n\n"
        "Сделай заметки аккуратнее: структурируй по заголовкам и пунктам.\n\n"
        f"Текст:\n{text}"
    )


def command_parser_prompt(user_command: str) -> str:
    return (
        "Ты парсер команд для безопасного ПК-помощника.\n"
        "Верни только JSON без пояснений и markdown.\n"
        "Формат:\n"
        '{\n  "action": "<allowed_action>",\n  "target": "<target_or_empty>",\n'
        '  "confidence": <0..1>\n}\n\n'
        "Разрешённые action:\n"
        "- open_app\n"
        "- open_url\n"
        "- create_note\n"
        "- save_session\n"
        "- summarize\n"
        "- start_listening\n"
        "- stop_listening\n"
        "- clear_session\n"
        "- show_status\n\n"
        "Запрещённые/опасные действия:\n"
        "- удаление файлов\n"
        "- форматирование дисков\n"
        "- команды cmd/powershell\n"
        "- работа с паролями\n"
        "- отправка сообщений\n"
        "- покупки и оплаты\n"
        "- изменение системных настроек\n\n"
        "Если команда опасная или не подходит, верни:\n"
        '{\n  "action": "forbidden",\n  "target": "",\n  "confidence": 1.0\n}\n\n'
        f"Команда пользователя: {user_command}"
    )

