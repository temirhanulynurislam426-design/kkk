"""Тесты для локального хранилища."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from app import storage


class TestStorage(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        root = Path(self.tmpdir.name)

        self.originals = {
            "DATA_DIR": storage.DATA_DIR,
            "NOTES_DIR": storage.NOTES_DIR,
            "SESSIONS_DIR": storage.SESSIONS_DIR,
            "TRANSCRIPTS_DIR": storage.TRANSCRIPTS_DIR,
            "LOGS_DIR": storage.LOGS_DIR,
            "SETTINGS_FILE": storage.SETTINGS_FILE,
            "VOSK_MODEL_DIR": storage.VOSK_MODEL_DIR,
        }

        storage.DATA_DIR = root / "data"
        storage.NOTES_DIR = storage.DATA_DIR / "notes"
        storage.SESSIONS_DIR = storage.DATA_DIR / "sessions"
        storage.TRANSCRIPTS_DIR = storage.DATA_DIR / "transcripts"
        storage.LOGS_DIR = storage.DATA_DIR / "logs"
        storage.SETTINGS_FILE = storage.DATA_DIR / "settings.json"
        storage.VOSK_MODEL_DIR = root / "models" / "vosk_model"

    def tearDown(self) -> None:
        for key, value in self.originals.items():
            setattr(storage, key, value)
        self.tmpdir.cleanup()

    def test_ensure_project_structure(self) -> None:
        ok, _ = storage.ensure_project_structure()
        self.assertTrue(ok)
        self.assertTrue(storage.NOTES_DIR.exists())
        self.assertTrue(storage.SESSIONS_DIR.exists())
        self.assertTrue(storage.TRANSCRIPTS_DIR.exists())
        self.assertTrue(storage.LOGS_DIR.exists())
        self.assertTrue(storage.SETTINGS_FILE.exists())

    def test_save_note_and_transcript(self) -> None:
        storage.ensure_project_structure()
        ok_note, note_path = storage.save_note("Тестовая заметка")
        ok_transcript, transcript_path = storage.save_transcript("Тестовый транскрипт")

        self.assertTrue(ok_note)
        self.assertTrue(ok_transcript)
        self.assertTrue(Path(note_path).exists())
        self.assertTrue(Path(transcript_path).exists())

    def test_save_and_load_settings(self) -> None:
        storage.ensure_project_structure()
        settings = storage.load_settings()
        settings["privacy_acknowledged"] = True
        ok, _ = storage.save_settings(settings)
        self.assertTrue(ok)

        loaded = storage.load_settings()
        self.assertTrue(loaded["privacy_acknowledged"])

    def test_save_session(self) -> None:
        storage.ensure_project_structure()
        payload = {
            "created_at": "2026-05-16T12:00:00",
            "mode": "Study Mode",
            "transcript": "Привет",
            "ai_response": "Ответ",
        }
        ok, session_path = storage.save_session(payload)
        self.assertTrue(ok)
        self.assertTrue(Path(session_path).exists())
        content = json.loads(Path(session_path).read_text(encoding="utf-8"))
        self.assertEqual(content["mode"], "Study Mode")


if __name__ == "__main__":
    unittest.main()

