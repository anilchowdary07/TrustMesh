"""Application configuration backed by Pydantic Settings."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables and optional .env file."""

    model_config = SettingsConfigDict(
        env_file=str(_ROOT_ENV) if _ROOT_ENV.exists() else ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    hindsight_base_url: str = "https://api.hindsight.ai"
    hindsight_api_key: str = ""

    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"

    mock_external_apis: bool = False

    merchant_salt_secret: str = "dev-returnshield-salt-secret-change-in-prod"
    shopify_webhook_secret: str = "dev-shopify-secret"
    woocommerce_webhook_secret: str = "dev-woocommerce-secret"
    logistics_api_key: str = "dev-logistics-key"
    returnshield_api_key: str = "dev-returnshield-api-key"
    outbound_callback_secret: str = "dev-outbound-callback-secret"

    database_path: str = "backend/data/returnshield.db"
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    default_merchant_id: str = "demo-store-in"

    @property
    def has_hindsight(self) -> bool:
        return bool(self.hindsight_api_key.strip()) and not self.mock_external_apis

    @property
    def has_groq(self) -> bool:
        return bool(self.groq_api_key.strip()) and not self.mock_external_apis

    @property
    def is_offline_fixture_mode(self) -> bool:
        return self.mock_external_apis or (not self.has_hindsight and not self.has_groq)

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def resolved_database_path(self) -> Path:
        p = Path(self.database_path)
        if p.is_absolute():
            return p
        project_root = Path(__file__).resolve().parents[2]
        return project_root / p


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
