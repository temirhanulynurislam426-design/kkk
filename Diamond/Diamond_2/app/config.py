"""Конфигурация путей и базовых настроек Diamond 2."""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = PROJECT_ROOT / "data"
NOTES_DIR = DATA_DIR / "notes"
SESSIONS_DIR = DATA_DIR / "sessions"
TRANSCRIPTS_DIR = DATA_DIR / "transcripts"
LOGS_DIR = DATA_DIR / "logs"
SETTINGS_FILE = DATA_DIR / "settings.json"

MODELS_DIR = PROJECT_ROOT / "models"
VOSK_MODEL_DIR = MODELS_DIR / "vosk_model"

LOG_FILE = LOGS_DIR / "app.log"

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "qwen2.5:7b"
OLLAMA_TIMEOUT_SEC = 45

MAX_CONTEXT_CHARS = 15_000

STUDY_MODES = [
    "Study Mode",
    "Meeting Mode",
    "PC Control Mode",
    "Notes Mode",
    "Listener Mode",
]

ALLOWED_ACTIONS = {
    "open_app",
    "open_url",
    "create_note",
    "save_session",
    "summarize",
    "start_listening",
    "stop_listening",
    "clear_session",
    "show_status",
}

APP_WHITELIST_COMMANDS = {
    "chrome": "start chrome",
    "vscode": "code",
    "notepad": "notepad",
    "calculator": "calc",
    "explorer": "explorer",
    "telegram": "telegram",
    "discord": "discord",
    "obsidian": "obsidian",
}

SETTINGS_DEFAULT = {
    "privacy_acknowledged": False,
    "default_mode": "Study Mode",
    "default_model": MODEL_NAME,
}

