"""Unit tests for configuration loading."""

from app.config import Settings


def test_settings_default_values():
    """Verify settings defaults are populated correctly."""
    settings = Settings()
    assert settings.APP_NAME == "Casagrand AI Sales Ecosystem"
    assert settings.APP_VERSION == "0.1.0"
    assert settings.HOST == "0.0.0.0"
    assert settings.PORT == 8000
    assert settings.GROQ_MODEL_PRIMARY in ["openai/gpt-oss-120b", "llama-3.3-70b-versatile"]
