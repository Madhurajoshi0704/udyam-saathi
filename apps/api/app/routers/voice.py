import base64
from uuid import UUID

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel, Field

from app.core.errors import ApiError
from app.core.security import CurrentUser
from app.schemas.api import Lang
from app.voice.base import ALLOWED_MIME, MAX_BYTES
from app.voice.factory import get_stt, get_tts

router = APIRouter(prefix="/voice", tags=["voice"])


class TranscribeOut(BaseModel):
    text: str
    lang: Lang
    provider: str
    is_sample: bool  # True when the mock returned a sample sentence instead of hearing her


@router.post("/transcribe", response_model=TranscribeOut)
async def transcribe(audio: UploadFile = File(...), lang: Lang = Form(...), user_id: UUID = CurrentUser):
    mime = (audio.content_type or "").split(";")[0]
    if mime not in ALLOWED_MIME:
        raise ApiError(415, "UNSUPPORTED_AUDIO", f"Audio type {mime} not allowed")
    data = await audio.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ApiError(413, "AUDIO_TOO_LARGE", "Keep each recording under 25 seconds")
    stt = get_stt()
    try:
        text = stt.transcribe(data, audio.filename or "audio.webm", mime, lang)
    except Exception:
        raise ApiError(503, "UPSTREAM_UNAVAILABLE", "Speech service is down. Please type instead.")
    finally:
        del data  # audio is never written anywhere
    return TranscribeOut(text=text, lang=lang, provider=stt.name, is_sample=stt.name == "mock")


class SpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    lang: Lang


class SpeakOut(BaseModel):
    audio_b64: str | None  # None = use the browser's own voice
    mime: str | None


@router.post("/speak", response_model=SpeakOut)
def speak(body: SpeakIn, user_id: UUID = CurrentUser):
    try:
        out = get_tts().speak(body.text, body.lang)
    except Exception:
        out = None
    if not out:
        return SpeakOut(audio_b64=None, mime=None)
    return SpeakOut(audio_b64=base64.b64encode(out[0]).decode(), mime=out[1])
