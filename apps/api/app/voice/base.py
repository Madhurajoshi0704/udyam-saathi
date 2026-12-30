"""Speech adapters. Audio is processed in memory and NEVER stored (privacy by design)."""
from typing import Protocol

LANG_CODES = {"mr": "mr-IN", "hi": "hi-IN", "en": "en-IN"}
MAX_SECONDS = 25           # Sarvam's REST limit is 30 s; we cap lower
MAX_BYTES = 2 * 1024 * 1024
ALLOWED_MIME = {"audio/webm", "audio/ogg", "audio/mp4", "audio/mpeg", "audio/wav", "audio/x-wav", "audio/aac"}


class STT(Protocol):
    name: str

    def transcribe(self, audio: bytes, filename: str, mime: str, lang: str) -> str: ...


class TTS(Protocol):
    name: str

    def speak(self, text: str, lang: str) -> tuple[bytes, str] | None: ...
