"""One live check of all three Sarvam services, before the provider switches are turned on.

Bulbul speaks a Marathi sentence, Saaras turns that audio back into text, and sarvam-105b
picks the FSSAI record for a Marathi question. It uses the key whatever VOICE_PROVIDER and
LLM_PROVIDER say, so we can confirm Sarvam works before anyone relies on it.

It spends credits, so a result is kept for an hour and repeated calls get that copy.
Nothing personal goes to Sarvam: the sentence and question are fixed.
"""
import json
import time
from datetime import datetime, timedelta, timezone

from psycopg import Connection

from app.core.config import get_settings
from app.llm.base import load_prompt
from app.llm.sarvam_llm import SarvamLLM
from app.services.ask import PICK_SCHEMA
from app.voice.sarvam import SarvamSTT, SarvamTTS

SENTENCE = "मी कोल्हापूरमध्ये घरी उकडीचे मोदक बनवते."
QUESTION = "घरून मोदक विकायला मला FSSAI नोंदणी लागेल का?"
KEEP = timedelta(hours=1)


def _step(fn):
    t0 = time.monotonic()
    try:
        return {"ok": True, **fn(), "ms": int((time.monotonic() - t0) * 1000)}
    except Exception as e:  # report the failure, never raise: this is a diagnostic
        return {"ok": False, "error": f"{type(e).__name__}: {str(e)[:200]}", "ms": int((time.monotonic() - t0) * 1000)}


def run(conn: Connection) -> dict:
    s = get_settings()
    if not s.sarvam_api_key:
        return {"configured": False}
    row = conn.execute("SELECT value, updated_at FROM app_meta WHERE key = 'sarvam_check'").fetchone()
    if row and row["updated_at"] > datetime.now(timezone.utc) - KEEP:
        return {**json.loads(row["value"]), "cached": True}

    audio: dict = {}

    def tts():
        data, mime = SarvamTTS(s.sarvam_api_key, s.sarvam_tts_model, s.sarvam_tts_speaker).speak(SENTENCE, "mr")
        audio["bytes"], audio["mime"] = data, mime
        return {"bytes": len(data), "mime": mime}

    def stt():
        text = SarvamSTT(s.sarvam_api_key, s.sarvam_stt_model).transcribe(audio["bytes"], "check.mp3", audio["mime"], "mr")
        return {"heard": text}

    def llm():
        recs = [{"id": "r-fssai", "title": "FSSAI registration by annual turnover", "summary": "Food businesses up to Rs 1.5 crore turnover need FSSAI registration."},
                {"id": "r-gst", "title": "GST registration threshold for goods", "summary": "GST registration is needed above Rs 40 lakh turnover for goods."}]
        system, _ = load_prompt("pick_records")
        r = SarvamLLM(s.sarvam_api_key, s.sarvam_llm_model).generate_json(
            "ask", system, f"Records:\n{json.dumps(recs)}\n\n<question>{QUESTION}</question>", PICK_SCHEMA, {})
        return {"picked": r.data.get("cited_ids"), "answerable": r.data.get("answerable"), "right": r.data.get("cited_ids", [None])[:1] == ["r-fssai"]}

    out = {"configured": True, "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "tts": _step(tts), "said": SENTENCE}
    out["stt"] = _step(stt) if out["tts"]["ok"] else {"ok": False, "error": "skipped: no audio"}
    out["llm"] = _step(llm)
    conn.execute(
        """INSERT INTO app_meta (key, value) VALUES ('sarvam_check', %s)
           ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now()""",
        (json.dumps(out, ensure_ascii=False),),
    )
    return out
