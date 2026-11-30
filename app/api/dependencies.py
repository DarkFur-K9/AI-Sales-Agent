from fastapi import Depends
from app.config import Settings, get_settings


def get_current_settings(settings: Settings = Depends(get_settings)) -> Settings:
    """Dependency provider for application settings."""
    return settings
