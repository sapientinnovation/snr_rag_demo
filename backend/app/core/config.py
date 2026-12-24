from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]
REPOSITORY_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):

    APP_NAME: str = "SAPIENT AI Agent"
    APP_ENV: str = "development"
    DEBUG: bool = True

    GOOGLE_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    # SNR Electronics RAG configuration.
    RAG_ENABLED: bool = True
    RAG_EMBEDDING_MODEL: str = "gemini-embedding-001"
    RAG_EMBEDDING_DIMENSIONS: int = 768
    RAG_TOP_K: int = 5
    RAG_MIN_SIMILARITY: float = 0.30
    RAG_INDEX_PATH: str = "backend/data/snr_knowledge_index.json"

    DATABASE_URL: str = "sqlite:///./sapient.db"

    LOG_LEVEL: str = "INFO"

    model_config = SettingsConfigDict(
        # Support both common locations without requiring a particular working directory.
        env_file=(
            str(REPOSITORY_ROOT / ".env"),
            str(BACKEND_DIR / ".env"),
        ),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
