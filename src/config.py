"""
Centralized application configuration.
"""

import os
from dataclasses import dataclass, field
from functools import lru_cache

from dotenv import load_dotenv

# Load environment variables from .env if present
load_dotenv()


@dataclass
class Settings:
    """Holds global configuration with sane defaults."""

    base_url: str = field(default_factory=lambda: os.getenv("BASE_URL", "http://api.example.com"))

    deepseek_api_key: str | None = field(default_factory=lambda: os.getenv("DEEPSEEK_API_KEY"))
    deepseek_model: str = field(default_factory=lambda: os.getenv("DEEPSEEK_MODEL", "deepseek-chat"))
    deepseek_api_base: str = field(
        default_factory=lambda: os.getenv("DEEPSEEK_API_BASE", "https://api.deepseek.com")
    )
    deepseek_timeout: float = field(default_factory=lambda: float(os.getenv("DEEPSEEK_TIMEOUT", "30")))
    
    gemini_api_key: str | None = field(default_factory=lambda: os.getenv("GEMINI_API_KEY"))
    gemini_model: str = field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))
    gemini_api_base: str = field(
        default_factory=lambda: os.getenv("GEMINI_API_BASE", "https://generativelanguage.googleapis.com/v1beta")
    )
    gemini_timeout: float = field(default_factory=lambda: float(os.getenv("GEMINI_TIMEOUT", "30")))


@lru_cache()
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()

