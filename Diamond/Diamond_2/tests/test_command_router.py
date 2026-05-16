"""Тесты для безопасного роутера команд."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from app.command_router import (
    extract_json_block,
    heuristic_command_parse,
    interpret_command_with_qwen,
    validate_command,
)


class TestCommandRouter(unittest.TestCase):
    def test_extract_json_block_plain(self) -> None:
        payload = extract_json_block('{"action":"open_app","target":"notepad","confidence":0.9}')
        self.assertIsNotNone(payload)
        self.assertEqual(payload["action"], "open_app")

    def test_extract_json_block_markdown(self) -> None:
        payload = extract_json_block(
            "```json\n"
            '{"action":"open_app","target":"chrome","confidence":0.8}\n'
            "```"
        )
        self.assertIsNotNone(payload)
        self.assertEqual(payload["target"], "chrome")

    def test_validate_unknown_action(self) -> None:
        ok, message, _ = validate_command(
            {"action": "unknown_action", "target": "", "confidence": 0.9},
            source_text="сделай что-то",
        )
        self.assertFalse(ok)
        self.assertEqual(message, "Команда не разрешена.")

    def test_validate_dangerous_action(self) -> None:
        ok, message, _ = validate_command(
            {"action": "open_app", "target": "cmd", "confidence": 0.9},
            source_text="запусти cmd",
        )
        self.assertFalse(ok)
        self.assertEqual(message, "Я не выполняю опасные системные команды.")

    def test_heuristic_open_notepad(self) -> None:
        cmd = heuristic_command_parse("открой блокнот")
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd["action"], "open_app")
        self.assertEqual(cmd["target"], "notepad")

    @patch("app.command_router.ask_qwen")
    def test_interpret_command_with_qwen(self, mock_ask_qwen) -> None:
        mock_ask_qwen.return_value = '{"action":"open_app","target":"notepad","confidence":0.95}'
        command, error = interpret_command_with_qwen("открой блокнот")
        self.assertEqual(error, "")
        self.assertIsNotNone(command)
        self.assertEqual(command["action"], "open_app")
        self.assertEqual(command["target"], "notepad")

    @patch("app.command_router.ask_qwen")
    def test_non_json_fallback(self, mock_ask_qwen) -> None:
        mock_ask_qwen.return_value = "Открываю блокнот"
        command, error = interpret_command_with_qwen("открой блокнот")
        self.assertIsNotNone(command)
        self.assertIn("локальное правило", error.lower())


if __name__ == "__main__":
    unittest.main()

