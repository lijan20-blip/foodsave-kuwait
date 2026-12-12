"""Application configuration loaded from environment variables.

All secrets come from the environment. Never hardcode production credentials.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BASE_DIR.parent


def _bool(name: str, default: bool) -> bool:
    v = os.getenv(name)
    if v is None:
        return default
    return v.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    app_name: str = "FoodSave Kuwait"
    app_env: str = field(default_factory=lambda: os.getenv("APP_ENV", "local"))  # local | staging | production
    secret_key: str = field(default_factory=lambda: os.getenv("APP_SECRET_KEY", "dev-only-change-me"))
    database_url: str = field(
        default_factory=lambda: os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'storage' / 'foodsave.sqlite'}")
    )
    timezone: str = "Asia/Kuwait"
    currency: str = "KWD"

    # OTP
    otp_dev_mode: bool = field(default_factory=lambda: _bool("OTP_DEV_MODE", True))
    otp_ttl_seconds: int = 300
    otp_max_attempts: int = 5
    otp_resend_cooldown_seconds: int = 60
    otp_max_per_hour: int = 5

    # Tokens
    token_ttl_days: int = 30

    # Reservations
    reservation_ttl_minutes: int = 15

    # Payments
    payment_gateway: str = field(default_factory=lambda: os.getenv("PAYMENT_GATEWAY", "mock"))  # mock | myfatoorah | tap
    payment_webhook_secret: str = field(default_factory=lambda: os.getenv("PAYMENT_WEBHOOK_SECRET", "dev-webhook-secret"))
    platform_commission_bps: int = field(default_factory=lambda: int(os.getenv("PLATFORM_COMMISSION_BPS", "1500")))  # 15%

    # AI
    ai_service_url: str = field(default_factory=lambda: os.getenv("AI_SERVICE_URL", ""))  # empty = in-process
    ai_internal_token: str = field(default_factory=lambda: os.getenv("AI_INTERNAL_TOKEN", "dev-internal-token"))
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    openai_model: str = field(default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
    # Google AI Studio (Gemini API). Preferred over OpenAI when set. Model name is configurable.
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))
    gemini_model: str = field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-3.7-flash"))

    # Push
    fcm_server_key: str = field(default_factory=lambda: os.getenv("FCM_CREDENTIALS_JSON", ""))

    # Impact conversion factors (documented in docs/IMPACT_METHODOLOGY.md; configurable assumptions)
    co2e_kg_per_kg_food: float = field(default_factory=lambda: float(os.getenv("CO2E_KG_PER_KG_FOOD", "2.5")))
    default_meal_weight_kg: float = 0.4

    cors_origins: str = field(default_factory=lambda: os.getenv("CORS_ORIGINS", "*"))

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    def validate(self) -> None:
        """Refuse to boot production with insecure development settings."""
        if self.is_production:
            problems = []
            if self.otp_dev_mode:
                problems.append("OTP_DEV_MODE must be false in production")
            if self.secret_key.startswith("dev-") or len(self.secret_key) < 32:
                problems.append("APP_SECRET_KEY must be a strong random value (>=32 chars)")
            if self.payment_gateway == "mock":
                problems.append("PAYMENT_GATEWAY=mock is not allowed in production")
            if self.payment_webhook_secret.startswith("dev-"):
                problems.append("PAYMENT_WEBHOOK_SECRET must be set")
            if self.ai_internal_token.startswith("dev-"):
                problems.append("AI_INTERNAL_TOKEN must be set")
            if problems:
                raise RuntimeError("Insecure production configuration: " + "; ".join(problems))


settings = Settings()
