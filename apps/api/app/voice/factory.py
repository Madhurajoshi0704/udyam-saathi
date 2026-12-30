from app.core.config import get_settings
from app.voice.mock import MockSTT, MockTTS


def get_stt():
    s = get_settings()
    if s.voice_provider == "sarvam" and s.sarvam_api_key:
        from app.voice.sarvam import SarvamSTT

        return SarvamSTT(s.sarvam_api_key, s.sarvam_stt_model)
    return MockSTT()


def get_tts():
    s = get_settings()
    if s.voice_provider == "sarvam" and s.sarvam_api_key:
        from app.voice.sarvam import SarvamTTS

        return SarvamTTS(s.sarvam_api_key, s.sarvam_tts_model, s.sarvam_tts_speaker)
    return MockTTS()
