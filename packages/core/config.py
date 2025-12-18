"""Configuration management using pydantic-settings"""

from functools import lru_cache
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings"""

    # Bytez API Configuration
    bytez_api_key: Optional[str] = Field(default=None, env="BYTEZ_API_KEY")
    bytez_embed_model: str = Field(default="nomic-ai/nomic-embed-text-v1.5", env="BYTEZ_EMBED_MODEL")
    bytez_plan_model: str = Field(default="facebook/bart-large-cnn", env="BYTEZ_PLAN_MODEL")
    bytez_classify_model: str = Field(default="facebook/bart-large-mnli", env="BYTEZ_CLASSIFY_MODEL")
    bytez_summarize_model: str = Field(default="facebook/bart-large-cnn", env="BYTEZ_SUMMARIZE_MODEL")
    
    # Connector Rate Limiting
    arxiv_min_interval_seconds: float = Field(default=3.0, env="ARXIV_MIN_INTERVAL_SECONDS")
    semscholar_min_interval_seconds: float = Field(default=1.0, env="SEMSCHOLAR_MIN_INTERVAL_SECONDS")
    
    semantic_scholar_api_key: str = ""

    # Database
    postgres_user: str = "autscholar"
    postgres_password: str = "autscholar_dev_password"
    postgres_db: str = "autscholar"
    postgres_host: str = "db"
    postgres_port: int = 5432

    # Redis
    redis_host: str = "redis"
    redis_port: int = 6379

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Worker
    worker_concurrency: int = 4

    # UI
    ui_host: str = "0.0.0.0"
    ui_port: int = 8501
    api_base_url: str = "http://api:8000"

    # Environment
    environment: str = "development"
    log_level: str = "INFO"

    @property
    def database_url(self) -> str:
        """Construct database URL"""
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        """Construct Redis URL"""
        return f"redis://{self.redis_host}:{self.redis_port}/0"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        extra = "allow"  # Allow extra fields from .env


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()


# Global settings instance
settings = get_settings()
