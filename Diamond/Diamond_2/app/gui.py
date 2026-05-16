"""GUI-приложение Diamond 2 на PySide6."""

from __future__ import annotations

import sys
from datetime import datetime
from typing import Callable, Optional

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.actions import execute_action
from app.command_router import interpret_command_with_qwen
from app.config import STUDY_MODES, VOSK_MODEL_DIR
from app.logger import get_logger, log_error
from app.ollama_client import (
    answer_from_context,
    extract_action_items,
    explain_simple,
    generate_questions,
    summarize_session,
)
from app.speech_listener import SpeechListenerThread
from app.storage import (
    ensure_project_structure,
    load_settings,
    save_session,
    save_settings,
    save_transcript,
)

PRIVACY_WARNING = (
    "Diamond 2 может слушать микрофон. Используй запись только там, где это разрешено. "
    "Не записывай чужие разговоры без согласия."
)


class AIWorker(QThread):
    """Фоновый поток для запросов к Ollama, чтобы не блокировать GUI."""

    result_ready = Signal(str)
    error = Signal(str)

    def __init__(self, task: Callable[..., str], *args: object) -> None:
        super().__init__()
        self.task = task
        self.args = args

    def run(self) -> None:
        try:
            result = self.task(*self.args)
            self.result_ready.emit(result)
        except Exception as exc:
            log_error("Ошибка AIWorker", exc)
            self.error.emit(f"Ошибка обработки AI: {exc}")


class DiamondWindow(QWidget):
    """Главное окно Diamond 2."""

    def __init__(self) -> None:
        super().__init__()
        self.logger = get_logger("diamond2.gui")

        self.settings = load_settings()
        self.speech_thread: Optional[SpeechListenerThread] = None
        self.ai_thread: Optional[AIWorker] = None
        self.is_listening = False
        self.session_chunks: list[str] = []

        self.setWindowTitle("Diamond 2")
        self.resize(1000, 760)
        self._build_ui()
        self._set_initial_state()
        self._show_privacy_warning_if_needed()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("Режим:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(STUDY_MODES)
        self.mode_combo.setCurrentText(self.settings.get("default_mode", "Study Mode"))
        mode_row.addWidget(self.mode_combo)
        layout.addLayout(mode_row)

        layout.addWidget(QLabel("Текущий распознанный текст:"))
        self.transcript_edit = QTextEdit()
        self.transcript_edit.setReadOnly(True)
        layout.addWidget(self.transcript_edit)

        self.partial_label = QLabel("Промежуточное распознавание: -")
        layout.addWidget(self.partial_label)

        layout.addWidget(QLabel("Ответ AI:"))
        self.ai_response_edit = QTextEdit()
        self.ai_response_edit.setReadOnly(True)
        layout.addWidget(self.ai_response_edit)

        listen_row = QHBoxLayout()
        self.btn_start_listen = QPushButton("Начать слушать")
        self.btn_stop_listen = QPushButton("Остановить слушать")
        listen_row.addWidget(self.btn_start_listen)
        listen_row.addWidget(self.btn_stop_listen)
        layout.addLayout(listen_row)

        ai_row = QHBoxLayout()
        self.btn_summary = QPushButton("Конспект")
        self.btn_questions = QPushButton("Вопросы")
        self.btn_answer = QPushButton("Ответ")
        self.btn_explain = QPushButton("Объяснить проще")
        self.btn_tasks = QPushButton("Задачи")
        for btn in (
            self.btn_summary,
            self.btn_questions,
            self.btn_answer,
            self.btn_explain,
            self.btn_tasks,
        ):
            ai_row.addWidget(btn)
        layout.addLayout(ai_row)

        session_row = QHBoxLayout()
        self.btn_save_session = QPushButton("Сохранить сессию")
        self.btn_clear = QPushButton("Очистить")
        session_row.addWidget(self.btn_save_session)
        session_row.addWidget(self.btn_clear)
        layout.addLayout(session_row)

        command_row = QHBoxLayout()
        self.command_input = QLineEdit()
        self.command_input.setPlaceholderText("Пример: открой блокнот")
        self.btn_execute_command = QPushButton("Выполнить команду")
        command_row.addWidget(QLabel("Ручная команда:"))
        command_row.addWidget(self.command_input)
        command_row.addWidget(self.btn_execute_command)
        layout.addLayout(command_row)

        self.status_label = QLabel("Статус: готов.")
        layout.addWidget(self.status_label)

        self.btn_start_listen.clicked.connect(self.start_listening_action)
        self.btn_stop_listen.clicked.connect(self.stop_listening_action)
        self.btn_summary.clicked.connect(self.summarize_action)
        self.btn_questions.clicked.connect(self.questions_action)
        self.btn_answer.clicked.connect(self.answer_action)
        self.btn_explain.clicked.connect(self.explain_action)
        self.btn_tasks.clicked.connect(self.tasks_action)
        self.btn_save_session.clicked.connect(self._save_session_ui)
        self.btn_clear.clicked.connect(self.clear_session_action)
        self.btn_execute_command.clicked.connect(self.execute_manual_command)

    def _set_initial_state(self) -> None:
        ok, message = ensure_project_structure()
        if not ok:
            self._set_ai_message(message)
        self.btn_stop_listen.setEnabled(False)

    def _show_privacy_warning_if_needed(self) -> None:
        if self.settings.get("privacy_acknowledged", False):
            return

        msg = QMessageBox(self)
        msg.setWindowTitle("Важное предупреждение")
        msg.setText(PRIVACY_WARNING)
        msg.setIcon(QMessageBox.Warning)
        msg.addButton("Понятно", QMessageBox.AcceptRole)
        msg.exec()

        self.settings["privacy_acknowledged"] = True
        ok, result = save_settings(self.settings)
        if not ok:
            self._set_status(result)

    def _set_status(self, text: str) -> None:
        self.status_label.setText(f"Статус: {text}")

    def _set_ai_message(self, text: str) -> None:
        self.ai_response_edit.setPlainText(text)

    def _append_transcript(self, text: str) -> None:
        clean = text.strip()
        if not clean:
            return
        self.session_chunks.append(clean)
        self.transcript_edit.append(clean)

    def _get_session_text(self) -> str:
        return "\n".join(self.session_chunks).strip()

    def _toggle_ai_buttons(self, enabled: bool) -> None:
        for btn in (
            self.btn_summary,
            self.btn_questions,
            self.btn_answer,
            self.btn_explain,
            self.btn_tasks,
        ):
            btn.setEnabled(enabled)

    def _start_ai_task(self, task: Callable[..., str], *args: object) -> bool:
        if self.ai_thread is not None and self.ai_thread.isRunning():
            self._set_status("Подожди завершения текущей AI-задачи.")
            return False

        self.ai_thread = AIWorker(task, *args)
        self.ai_thread.result_ready.connect(self._on_ai_result)
        self.ai_thread.error.connect(self._on_ai_error)
        self.ai_thread.finished.connect(lambda: self._toggle_ai_buttons(True))
        self._toggle_ai_buttons(False)
        self.ai_thread.start()
        return True

    def _on_ai_result(self, text: str) -> None:
        self._set_ai_message(text)
        self._set_status("AI-ответ готов.")

    def _on_ai_error(self, text: str) -> None:
        self._set_ai_message(text)
        self._set_status("Ошибка AI.")

    def _on_recognized_text(self, text: str) -> None:
        self._append_transcript(text)
        self.partial_label.setText("Промежуточное распознавание: -")

    def _on_partial_text(self, text: str) -> None:
        self.partial_label.setText(f"Промежуточное распознавание: {text}")

    def _on_listener_error(self, message: str) -> None:
        self._set_ai_message(message)
        self._set_status("Ошибка слушания.")

    def _on_listening_state(self, state: bool) -> None:
        self.is_listening = state
        self.btn_start_listen.setEnabled(not state)
        self.btn_stop_listen.setEnabled(state)
        self._set_status("слушаю..." if state else "слушание остановлено.")

    def start_listening_action(self) -> str:
        if not self.settings.get("privacy_acknowledged", False):
            self._show_privacy_warning_if_needed()

        if self.is_listening:
            message = "Слушание уже запущено."
            self._set_status(message)
            return message

        self.speech_thread = SpeechListenerThread(VOSK_MODEL_DIR)
        self.speech_thread.text_ready.connect(self._on_recognized_text)
        self.speech_thread.partial_ready.connect(self._on_partial_text)
        self.speech_thread.error.connect(self._on_listener_error)
        self.speech_thread.listening_state.connect(self._on_listening_state)
        self.speech_thread.start()
        self._set_status("запускаю слушание...")
        return "Запускаю Listening Mode."

    def stop_listening_action(self) -> str:
        if self.speech_thread is None or not self.speech_thread.isRunning():
            message = "Слушание уже остановлено."
            self._set_status(message)
            return message

        self.speech_thread.stop()
        self.speech_thread.wait(1500)
        self._set_status("слушание остановлено.")
        return "Listening Mode остановлен."

    def summarize_action(self) -> str:
        text = self._get_session_text()
        if not text:
            message = "Пустой текст для summary."
            self._set_ai_message(message)
            return message
        started = self._start_ai_task(summarize_session, text)
        return "Готовлю конспект..." if started else "AI уже выполняет другую задачу."

    def questions_action(self) -> str:
        text = self._get_session_text()
        if not text:
            message = "Пустой текст для вопросов."
            self._set_ai_message(message)
            return message
        started = self._start_ai_task(generate_questions, text)
        return "Генерирую вопросы..." if started else "AI уже выполняет другую задачу."

    def answer_action(self) -> str:
        text = self._get_session_text()
        if not text:
            message = "Пустой текст для ответа."
            self._set_ai_message(message)
            return message

        question, ok = QInputDialog.getText(self, "Ответ по контексту", "Введи вопрос:")
        if not ok:
            return "Операция отменена пользователем."
        if not question.strip():
            message = "Пустой вопрос пользователя."
            self._set_ai_message(message)
            return message

        started = self._start_ai_task(answer_from_context, text, question)
        return "Готовлю ответ..." if started else "AI уже выполняет другую задачу."

    def explain_action(self) -> str:
        text = self._get_session_text()
        if not text:
            message = "Пустой текст для объяснения."
            self._set_ai_message(message)
            return message
        started = self._start_ai_task(explain_simple, text)
        return (
            "Объясняю проще..." if started else "AI уже выполняет другую задачу."
        )

    def tasks_action(self) -> str:
        text = self._get_session_text()
        if not text:
            message = "Пустой текст для выделения задач."
            self._set_ai_message(message)
            return message
        started = self._start_ai_task(extract_action_items, text)
        return "Извлекаю задачи..." if started else "AI уже выполняет другую задачу."

    def _save_session_logic(self) -> str:
        text = self._get_session_text()
        ai_text = self.ai_response_edit.toPlainText().strip()

        if not text and not ai_text:
            return "Сессия пустая, сохранять нечего."

        payload = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "mode": self.mode_combo.currentText(),
            "transcript": text,
            "ai_response": ai_text,
        }

        ok_session, session_message = save_session(payload)
        if not ok_session:
            return session_message

        transcript_result = "Транскрипт пустой, отдельный файл не создан."
        if text:
            ok_transcript, transcript_message = save_transcript(text)
            transcript_result = (
                f"Транскрипт: {transcript_message}"
                if ok_transcript
                else transcript_message
            )

        return f"Сессия сохранена: {session_message}\n{transcript_result}"

    def _save_session_ui(self) -> None:
        result = self._save_session_logic()
        self._set_ai_message(result)
        self._set_status("сессия сохранена." if "Сессия сохранена" in result else "ошибка сохранения.")

    def clear_session_action(self) -> str:
        self.session_chunks.clear()
        self.transcript_edit.clear()
        self.partial_label.setText("Промежуточное распознавание: -")
        self.ai_response_edit.clear()
        self._set_status("сессия очищена.")
        return "Сессия очищена."

    def show_status_action(self) -> str:
        mode = self.mode_combo.currentText()
        listen_text = "включено" if self.is_listening else "выключено"
        return (
            f"Режим: {mode}\n"
            f"Listening: {listen_text}\n"
            f"Фрагментов в сессии: {len(self.session_chunks)}"
        )

    def execute_manual_command(self) -> None:
        user_command = self.command_input.text().strip()
        if not user_command:
            self._set_ai_message("Пользователь ввёл пустую команду.")
            self._set_status("пустая команда.")
            return

        parsed, note = interpret_command_with_qwen(user_command)
        if parsed is None:
            self._set_ai_message(note)
            self._set_status("команда отклонена.")
            return

        callbacks = {
            "save_session": self._save_session_logic,
            "summarize": self.summarize_action,
            "start_listening": self.start_listening_action,
            "stop_listening": self.stop_listening_action,
            "clear_session": self.clear_session_action,
            "show_status": self.show_status_action,
        }

        result = execute_action(
            parsed,
            callbacks=callbacks,
            session_text=self._get_session_text(),
        )

        if note:
            result = f"{note}\n{result}"

        self._set_ai_message(result)
        self._set_status("команда выполнена.")
        self.command_input.clear()

    def closeEvent(self, event) -> None:  # type: ignore[override]
        """Аккуратно останавливает фоновые потоки при закрытии окна."""
        try:
            if self.speech_thread is not None and self.speech_thread.isRunning():
                self.speech_thread.stop()
                self.speech_thread.wait(1500)
            if self.ai_thread is not None and self.ai_thread.isRunning():
                self.ai_thread.quit()
                self.ai_thread.wait(1000)
        except Exception as exc:
            log_error("Ошибка при закрытии приложения", exc)
        event.accept()


def run_app() -> int:
    """Запускает Qt-приложение."""
    app = QApplication(sys.argv)
    window = DiamondWindow()
    window.show()
    return app.exec()

