"""Runtime configuration.

Two layers:

* ``Settings``: environment / ``.env`` (URLs, secrets, which YAML to use). Every paid-provider
  key is optional so the app starts without any of them; code that needs one calls
  ``Settings.require_secret`` at the point of use.
* ``AppConfig``: one experiment / deployment profile loaded from ``configs/<name>.yaml``
  (embedder, sparse encoder, retrieval, reranker, guard, LLM, chunking, pricing). Model names
  live only here, never in business code.

Select the profile with ``DOCMIND_CONFIG=configs/<name>.yaml``.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_CONFIG = "configs/hybrid_rerank.yaml"


class Settings(BaseSettings):
    """Process settings from environment variables and ``.env``."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["dev", "test", "prod"] = "dev"
    docmind_config: str = DEFAULT_CONFIG

    database_url: str = "postgresql+psycopg://docmind:docmind@localhost:5433/docmind"
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: SecretStr | None = None

    jwt_secret: SecretStr = SecretStr("change-me")
    jwt_expire_minutes: int = 12 * 60

    ollama_base_url: str = "http://localhost:11434"
    # Hugging Face / FastEmbed model cache. Keep it off C: (relative = inside the project, on D:).
    # Pass it as cache_dir explicitly: pydantic does not export .env values to os.environ.
    hf_home: str = ".cache/huggingface"

    # Paid providers: optional, only needed by the configs that use them.
    anthropic_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    cohere_api_key: SecretStr | None = None

    langfuse_public_key: SecretStr | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_host: str = "https://cloud.langfuse.com"

    api_base_url: str = "http://localhost:8001"

    @property
    def tracing_enabled(self) -> bool:
        # An empty ``LANGFUSE_PUBLIC_KEY=`` in .env parses as SecretStr(""), not None.
        return all(
            key is not None and key.get_secret_value()
            for key in (self.langfuse_public_key, self.langfuse_secret_key)
        )

    def require_secret(self, name: str) -> str:
        """Return the secret value of field ``name`` or raise a clear error if it is unset."""
        value = getattr(self, name, None)
        if not isinstance(value, SecretStr) or not value.get_secret_value():
            raise MissingSecretError(name)
        return value.get_secret_value()


class MissingSecretError(RuntimeError):
    """A provider was selected in the YAML config but its API key is not set."""

    def __init__(self, name: str) -> None:
        super().__init__(f"{name.upper()} is not set; add it to .env or pick another config")
        self.name = name


# --------------------------------------------------------------------------- YAML profile


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


EmbedderProvider = Literal["ollama", "fastembed", "openai", "sentence_transformers"]
SparseProvider = Literal["fastembed"]
RerankerProvider = Literal["none", "fastembed", "cohere", "sentence_transformers"]
LLMProvider = Literal["ollama", "anthropic", "openai"]


class EmbedderConfig(_Strict):
    """Dense embedder. ``key`` names the Qdrant collection: ``chunks__<key>``."""

    provider: EmbedderProvider
    model: str
    dim: int = Field(gt=0)
    key: str = Field(pattern=r"^[a-z0-9_]+$")
    batch_size: int = Field(default=32, gt=0)
    query_prefix: str = ""
    document_prefix: str = ""


class SparseConfig(_Strict):
    """Sparse (BM25-style) encoder used for the keyword half of hybrid search."""

    provider: SparseProvider = "fastembed"
    model: str = "Qdrant/bm25"


class RetrievalConfig(_Strict):
    mode: Literal["dense", "sparse", "hybrid"] = "hybrid"
    prefetch_k: int = Field(default=30, gt=0)  # candidates per branch before fusion
    fusion_k: int = Field(default=30, gt=0)  # candidates kept after RRF (input to reranker)
    rrf_k: int = Field(default=60, gt=0)  # RRF constant
    top_k: int = Field(default=5, gt=0)  # chunks passed to the LLM
    prefer_latest: bool = False  # move older versions of a retrieved document back (U1)
    drop_older: bool = False  # with prefer_latest: drop them from the LLM context instead


class RerankerConfig(_Strict):
    provider: RerankerProvider = "none"
    model: str | None = None

    @model_validator(mode="after")
    def _model_required(self) -> RerankerConfig:
        if self.provider != "none" and not self.model:
            raise ValueError("reranker.model is required unless provider is 'none'")
        return self

    @property
    def enabled(self) -> bool:
        return self.provider != "none"


class GuardConfig(_Strict):
    """Refusal thresholds (task C4)."""

    min_rerank_score: float | None = None  # None: only the LLM's ``answerable`` flag decides
    min_dense_score: float | None = None  # fallback when the reranker is disabled


class LLMConfig(_Strict):
    provider: LLMProvider
    model: str
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_tokens: int = Field(default=1024, gt=0)
    num_ctx: int = Field(default=8192, gt=0)  # Ollama context window
    think: bool = False  # Qwen 3.x reasoning mode; off for speed and clean JSON
    timeout_s: float = Field(default=120.0, gt=0)


class ChunkingConfig(_Strict):
    min_tokens: int = Field(default=300, gt=0)
    max_tokens: int = Field(default=600, gt=0)
    overlap_tokens: int = Field(default=50, ge=0)

    @model_validator(mode="after")
    def _bounds(self) -> ChunkingConfig:
        if self.min_tokens > self.max_tokens:
            raise ValueError("chunking.min_tokens must be <= max_tokens")
        if self.overlap_tokens >= self.max_tokens:
            raise ValueError("chunking.overlap_tokens must be < max_tokens")
        return self


class ModelPrice(_Strict):
    """USD per 1M tokens. Local models are 0."""

    input_per_mtok: float = Field(default=0.0, ge=0.0)
    output_per_mtok: float = Field(default=0.0, ge=0.0)


class AppConfig(_Strict):
    """One profile from ``configs/*.yaml``."""

    name: str
    description: str = ""
    embedder: EmbedderConfig
    sparse: SparseConfig | None = None
    retrieval: RetrievalConfig = RetrievalConfig()
    reranker: RerankerConfig = RerankerConfig()
    guard: GuardConfig = GuardConfig()
    llm: LLMConfig
    chunking: ChunkingConfig = ChunkingConfig()
    # Keyed by model name (embedder / reranker / llm); unknown models cost 0.
    pricing: dict[str, ModelPrice] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _sparse_for_hybrid(self) -> AppConfig:
        if self.retrieval.mode in ("sparse", "hybrid") and self.sparse is None:
            raise ValueError(f"retrieval.mode={self.retrieval.mode!r} needs a 'sparse' section")
        return self

    @property
    def collection_name(self) -> str:
        return collection_name(self.embedder.key)


def collection_name(embedder_key: str) -> str:
    """Qdrant collection for an embedder: one collection per embedding config."""
    if not re.fullmatch(r"[a-z0-9_]+", embedder_key):
        raise ValueError(f"invalid embedder key: {embedder_key!r}")
    return f"chunks__{embedder_key}"


def load_config(path: str | Path) -> AppConfig:
    """Parse and validate one YAML profile."""
    p = Path(path)
    with p.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"{p}: top level must be a mapping")
    return AppConfig.model_validate(data)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


@lru_cache(maxsize=1)
def get_config() -> AppConfig:
    """The active profile selected by ``DOCMIND_CONFIG``."""
    return load_config(get_settings().docmind_config)
