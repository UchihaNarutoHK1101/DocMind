"""Pydantic Settings + YAML config loader."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    config_file: str = "configs/hybrid_rerank.yaml"
    database_url: str = "postgresql+psycopg://docmind:docmind@localhost:5432/docmind"
    qdrant_url: str = "http://localhost:6333"
    jwt_secret: str = "change-me"
    # TODO: load YAML from config_file into typed RetrievalConfig / ModelConfig


settings = Settings()
