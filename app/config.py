from functools import lru_cache
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration settings loaded from environment or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # General / Runtime
    APP_NAME: str = "Casagrand AI Sales Ecosystem"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Security
    ADMIN_API_KEY: Optional[str] = None
    SECRET_KEY: Optional[str] = "dev_secret_casagrand_change_in_production"

    # Database (Supabase) - Required in Phase 2
    SUPABASE_URL: Optional[str] = None
    SUPABASE_DB_URL: Optional[str] = None

    # Groq AI - Required in Phase 5
    GROQ_API_KEY: Optional[str] = None
    GROQ_MODEL_PRIMARY: str = "openai/gpt-oss-120b"
    GROQ_MODEL_FALLBACK: str = "openai/gpt-oss-20b"

    # Meta WhatsApp - Required in Phase 7
    WHATSAPP_PHONE_NUMBER_ID: Optional[str] = None
    WHATSAPP_ACCESS_TOKEN: Optional[str] = None
    WHATSAPP_VERIFY_TOKEN: Optional[str] = None
    META_APP_SECRET: Optional[str] = None


@lru_cache()
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
