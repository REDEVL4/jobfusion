from __future__ import annotations

from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "JobFusion API"
    APP_ENV: str = "dev"
    DEBUG: bool = True
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_PREFIX: str = "/api"
    API_PUBLIC_URL: str = "http://localhost:8000"
    CORS_ORIGINS: str = "http://localhost:3000"

    DATABASE_URL: str = "sqlite:///./jobfusion.db"
    REDIS_URL: str = "redis://localhost:6379/0"
    DISCOVERY_CACHE_TTL_SECONDS: int = 120
    LINKEDIN_HELPER_URL: str = "http://linkedin-helper:3010"

    JWT_SECRET: str = "change-me"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14

    S3_ENDPOINT_URL: str | None = None
    S3_PUBLIC_ENDPOINT_URL: str | None = None
    S3_BUCKET: str = "jobfusion-dev"
    S3_REGION: str = "us-east-1"
    S3_ACCESS_KEY: str = "minio"
    S3_SECRET_KEY: str = "miniosecret"
    S3_USE_SSL: bool = False
    S3_PRESIGNED_TTL_SECONDS: int = 900
    S3_MAX_UPLOAD_BYTES: int = 10 * 1024 * 1024

    OPENSEARCH_URL: str = "http://localhost:9200"
    OPENSEARCH_INDEX: str = "jobs_v1"
    USE_OPENSEARCH: bool = False

    LLM_PROVIDER: str = "mock"
    LLM_TIMEOUT_SECONDS: int = 90
    OPENAI_API_KEY: str | None = None
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-4.1-mini"
    OPENAI_COMPATIBLE_API_KEY: str | None = None
    OPENAI_COMPATIBLE_BASE_URL: str = "http://localhost:1234/v1"
    OPENAI_COMPATIBLE_MODEL: str = "local-model"
    AZURE_FOUNDRY_API_KEY: str | None = None
    AZURE_FOUNDRY_ENDPOINT: str | None = None
    AZURE_FOUNDRY_MODEL: str = "gpt-oss-120b"
    OLLAMA_BASE_URL: str = "http://host.docker.internal:11434"
    OLLAMA_MODEL: str = "gemma3:12b"

    CELERY_TASK_ALWAYS_EAGER: bool = True
    ENABLE_REMOTE_CONNECTORS: bool = True
    LOCAL_STORAGE_PATH: str = "storage"

    @property
    def cors_origins_list(self) -> list[str]:
        return [item.strip() for item in self.CORS_ORIGINS.split(",") if item.strip()]

    @property
    def local_storage_dir(self) -> Path:
        return Path(self.LOCAL_STORAGE_PATH)

    @field_validator("LLM_PROVIDER")
    @classmethod
    def validate_provider(cls, value: str) -> str:
        allowed = {"mock", "openai", "ollama", "openai_compatible", "azure_foundry"}
        if value not in allowed:
            raise ValueError(f"LLM_PROVIDER must be one of {sorted(allowed)}")
        return value


settings = Settings()
