"""Sarvam AI: Saaras (speech-to-text) and Bulbul (text-to-speech), over plain HTTPS.

Docs (checked 22 Dec 2026):
  https://docs.sarvam.ai/api/speech-to-text/transcribe   POST /speech-to-text, form data
  https://docs.sarvam.ai/api-reference-docs/text-to-speech/convert   POST /text-to-speech, JSON
The REST speech endpoint is meant for clips under 30 seconds; the web app stops recording at 25.
"""
import base64

import httpx

from app.voice.base import LANG_CODES

BASE = "https://api.sarvam.ai"


class SarvamSTT:
    name = "sarvam"

    def __init__(self, api_key: str, model: str):
        self.key, self.model = api_key, model

    def transcribe(self, audio: bytes, filename: str, mime: str, lang: str) -> str:
        r = httpx.post(
            f"{BASE}/speech-to-text",
            headers={"api-subscription-key": self.key},
            files={"file": (filename, audio, mime)},
            data={"model": self.model, "mode": "transcribe", "language_code": LANG_CODES[lang]},
            timeout=30,
        )
        r.raise_for_status()
        return r.json()["transcript"]


class SarvamTTS:
    name = "sarvam"

    def __init__(self, api_key: str, model: str, speaker: str = "priya"):
        self.key, self.model, self.speaker = api_key, model, speaker

    def speak(self, text: str, lang: str) -> tuple[bytes, str]:
        r = httpx.post(
            f"{BASE}/text-to-speech",
            headers={"api-subscription-key": self.key},
            json={"text": text[:2500], "language_code": LANG_CODES[lang], "model": self.model, "speaker": self.speaker,
                  "pace": 0.95, "output_audio_codec": "mp3"},
            timeout=30,
        )
        r.raise_for_status()
        return base64.b64decode(r.json()["audios"][0]), "audio/mpeg"


def translate(key: str, text: str, source: str, target: str) -> str:
    """Sarvam's translation model (Mayura), for advice she already read in another language.
    Docs (checked 23 Dec 2026): https://docs.sarvam.ai/api-reference-docs/text/translate
    POST /translate, JSON; input up to 1000 characters for mayura:v1; reply in translated_text."""
    r = httpx.post(
        f"{BASE}/translate",
        headers={"api-subscription-key": key},
        json={"input": text[:1000], "source_language_code": LANG_CODES[source], "target_language_code": LANG_CODES[target],
              "model": "mayura:v1", "mode": "formal", "speaker_gender": "Female", "numerals_format": "international"},
        timeout=15,
    )
    r.raise_for_status()
    return r.json()["translated_text"]
