"""All settings come from environment variables (see .env.example). No secrets in code."""
from functools import lru_cache
from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../../.env"), extra="ignore")

    # Neon (added through Vercel) sets both: DATABASE_URL goes through its connection
    # pooler, DATABASE_URL_UNPOOLED is a direct connection. We prefer the direct one
    # because migrations and the advisory lock in app/bootstrap.py need a real session.
    database_url: str = Field(
        default="postgresql://udyam:udyam@localhost:5432/udyam",
        validation_alias=AliasChoices("DATABASE_URL_UNPOOLED", "DATABASE_URL"),
    )
    jwt_secret: str = "dev-only-jwt-secret-replace-before-deploying"
    phone_pepper: str = "dev-only-pepper-replace-before-deploying"
    # No default: reviewer routes stay shut until REVIEWER_TOKEN is set (at least 24 characters).
    reviewer_token: str = ""
    cors_origins: str = "http://localhost:5173"

    # Providers: "mock" works with no keys. Real ones need the keys below.
    llm_provider: str = "mock"            # mock | anthropic | sarvam
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-opus-5-5"
    voice_provider: str = "mock"          # mock | sarvam
    # One-time codes by SMS. "none" until a real service is set up.
    otp_provider: str = "none"            # none | messagecentral | fast2sms
    messagecentral_customer_id: str | None = None
    messagecentral_key: str | None = None   # the account password, Base64-encoded, as the API asks
    messagecentral_password: str | None = None   # or the plain password; encoded on the server, never logged
    messagecentral_auth_token: str | None = None   # the token from the console (Developer Guide > API Credentials)
    fast2sms_key: str | None = None
    # Each SMS costs money, so a hard cap for the whole app per day, on top of 3 an hour per account.
    sms_daily_cap: int = 40
    sarvam_api_key: str | None = None
    sarvam_stt_model: str = "saaras:v4"
    sarvam_tts_model: str = "bulbul:v3"
    sarvam_tts_speaker: str = "priya"     # a woman's voice; bulbul:v3 speaker names are case-sensitive
    sarvam_llm_model: str = "sarvam-105b"

    # Ledger: until a REAL team member approves records, dev mode can also use
    # 'in_review' records. The UI then shows "Not yet verified" on every stamp.
    ledger_allow_unreviewed: bool = True

    # Run migrations and load the ledger when the server starts (hosted deploys only).
    auto_setup: bool = False

    # Path to the built web app (apps/web/dist). Set in the Docker image only.
    web_dist: str | None = None

    # Retrieval gate for the Ask box (tuned on eval/golden_set.yaml).
    retrieval_threshold: float = 0.30


@lru_cache
def get_settings() -> Settings:
    return Settings()
