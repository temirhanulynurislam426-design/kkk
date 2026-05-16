"""Поток офлайн-распознавания речи через Vosk."""

from __future__ import annotations

import json
import queue
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from app.logger import log_error

try:
    import sounddevice as sd
except ImportError:  # pragma: no cover
    sd = None

try:
    from vosk import KaldiRecognizer, Model, SetLogLevel
except ImportError:  # pragma: no cover
    KaldiRecognizer = None
    Model = None
    SetLogLevel = None

VOSK_MISSING_MESSAGE = (
    "Модель Vosk не найдена. Скачай русскую модель Vosk и положи её в папку "
    "models/vosk_model/"
)


def _looks_like_vosk_model(path: Path) -> bool:
    """Проверяет, что папка содержит структуру Vosk-модели."""
    required_dirs = ("am", "conf")
    for directory in required_dirs:
        if not (path / directory).exists():
            return False
    return True


class SpeechListenerThread(QThread):
    """Отдельный поток для работы с микрофоном и Vosk."""

    text_ready = Signal(str)
    partial_ready = Signal(str)
    error = Signal(str)
    listening_state = Signal(bool)

    def __init__(self, model_path: Path) -> None:
        super().__init__()
        self.model_path = model_path
        self._running = False
        self._audio_queue: queue.Queue[bytes] = queue.Queue()

    def stop(self) -> None:
        """Останавливает цикл прослушивания."""
        self._running = False

    @staticmethod
    def _parse_result(raw_json: str, key: str) -> str:
        try:
            data = json.loads(raw_json)
            value = data.get(key, "")
            return value.strip() if isinstance(value, str) else ""
        except Exception:
            return ""

    def _audio_callback(self, indata: bytes, frames: int, time_info: object, status: object) -> None:
        del frames, time_info
        if status and self._running:
            self.error.emit(f"Проблема аудиопотока: {status}")
        if self._running:
            self._audio_queue.put(bytes(indata))

    def _validate_environment(self) -> tuple[bool, str]:
        if sd is None:
            return False, "Библиотека sounddevice не установлена."
        if Model is None or KaldiRecognizer is None:
            return False, "Библиотека vosk не установлена."
        if not self.model_path.exists() or not _looks_like_vosk_model(self.model_path):
            return False, VOSK_MISSING_MESSAGE
        return True, ""

    def run(self) -> None:
        self._running = True
        is_ok, message = self._validate_environment()
        if not is_ok:
            self.error.emit(message)
            self._running = False
            return

        try:
            if SetLogLevel is not None:
                SetLogLevel(-1)
        except Exception:
            pass

        try:
            device_info = sd.query_devices(kind="input")
            sample_rate = int(device_info.get("default_samplerate", 16000))
            if sample_rate <= 0:
                sample_rate = 16000
        except Exception as exc:
            log_error("Ошибка проверки микрофона", exc)
            self.error.emit("Микрофон недоступен. Проверь устройство ввода и разрешения.")
            self._running = False
            return

        try:
            model = Model(str(self.model_path))
            recognizer = KaldiRecognizer(model, sample_rate)
        except Exception as exc:
            log_error("Ошибка инициализации Vosk", exc)
            self.error.emit("Не удалось инициализировать Vosk-модель.")
            self._running = False
            return

        try:
            with sd.RawInputStream(
                samplerate=sample_rate,
                blocksize=8000,
                dtype="int16",
                channels=1,
                callback=self._audio_callback,
            ):
                self.listening_state.emit(True)
                while self._running:
                    try:
                        data = self._audio_queue.get(timeout=0.2)
                    except queue.Empty:
                        continue

                    if recognizer.AcceptWaveform(data):
                        text = self._parse_result(recognizer.Result(), "text")
                        if text:
                            self.text_ready.emit(text)
                    else:
                        partial = self._parse_result(recognizer.PartialResult(), "partial")
                        if partial:
                            self.partial_ready.emit(partial)
        except Exception as exc:
            log_error("Ошибка во время распознавания речи", exc)
            self.error.emit("Ошибка во время работы с микрофоном.")
        finally:
            self._running = False
            self.listening_state.emit(False)
