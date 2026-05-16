"""Безопасное логирование ошибок в файл."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from typing import Optional

from app.config import LOG_FILE, LOGS_DIR


def get_logger(name: str = "diamond2") -> logging.Logger:
    """Возвращает настроенный logger, устойчивый к ошибкам записи."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    try:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            LOG_FILE,
            maxBytes=1_000_000,
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except Exception:
        # Если файл логов недоступен, приложение не должно падать.
        fallback_handler = logging.StreamHandler()
        fallback_handler.setFormatter(formatter)
        logger.addHandler(fallback_handler)

    return logger


def log_error(message: str, exc: Optional[BaseException] = None) -> None:
    """Пишет ошибку в лог, не пробрасывая исключения наружу."""
    logger = get_logger()
    try:
        if exc is None:
            logger.error(message)
        else:
            logger.error("%s | %s", message, exc, exc_info=True)
    except Exception:
        # Защита от падения из-за внутренних ошибок логера.
        pass

