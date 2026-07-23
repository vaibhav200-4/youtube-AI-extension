"""Centralized application configuration."""
from functools import lru_cache
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """Application settings loaded from environment variables and ``.env``."""
    openrouter_api_key: str = Field(min_length=1)
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = "google/gemma-4-26b-a4b-it:free"
    embedding_model_name: str = "intfloat/multilingual-e5-large"
    host: str = "0.0.0.0"
    port: int = Field(default=8000, ge=1, le=65535)
    log_level: str = "INFO"
    allowed_origins: list[str] = Field(default_factory=lambda: ["*"])
    request_timeout_seconds: float = Field(default=60, gt=0, le=300)
    max_question_length: int = Field(default=2000, ge=1)
    chunk_size: int = Field(default=800, ge=100)
    chunk_overlap: int = Field(default=150, ge=0)
    retrieval_top_k: int = Field(default=4, ge=1, le=20)
    vector_store_cache_size: int = Field(default=20, ge=1, le=100)
    transcript_cache_size: int = Field(default=50, ge=1, le=500)
    retry_attempts: int = Field(default=3, ge=1, le=5)
    retry_backoff_seconds: float = Field(default=1.0, gt=0, le=30)
    llm_temperature: float = Field(default=0, ge=0, le=2)
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def parse_allowed_origins(cls, value: object) -> object:
        """Normalize a comma-separated CORS origin value."""
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("chunk_overlap")
    @classmethod
    def validate_chunk_overlap(cls, value: int, info) -> int:
        """Ensure chunks always advance during splitting."""
        if "chunk_size" in info.data and value >= info.data["chunk_size"]:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        return value

@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance."""
    return Settings()

settings = get_settings()
