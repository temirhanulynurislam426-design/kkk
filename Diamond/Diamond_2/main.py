"""Точка входа для запуска Diamond 2."""

from __future__ import annotations

import sys


def main() -> int:
    """Запускает GUI-приложение."""
    try:
        from app.gui import run_app
    except ImportError as exc:
        print(
            "Ошибка импорта зависимостей. Установи пакеты командой: "
            "pip install -r requirements.txt"
        )
        print(f"Детали: {exc}")
        return 1

    return run_app()


if __name__ == "__main__":
    sys.exit(main())

