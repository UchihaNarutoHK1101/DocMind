"""Config loading: every shipped YAML validates; env overrides; secrets optional."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from docmind.config import (
    AppConfig,
    MissingSecretError,
    Settings,
    collection_name,
    load_config,
)

CONFIGS = sorted(Path("configs").glob("*.yaml"))


@pytest.mark.parametrize("path", CONFIGS, ids=lambda p: p.stem)
def test_shipped_configs_validate(path: Path) -> None:
    cfg = load_config(path)
    assert cfg.name == path.stem
    assert cfg.collection_name == f"chunks__{cfg.embedder.key}"


def test_default_config_is_local_and_free() -> None:
    cfg = load_config(Settings(_env_file=None).docmind_config)
    assert cfg.embedder.provider == "ollama"
    assert cfg.llm.provider == "ollama"
    assert cfg.reranker.provider in ("none", "fastembed", "sentence_transformers")


def test_env_selects_config(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DOCMIND_CONFIG", "configs/baseline.yaml")
    assert Settings(_env_file=None).docmind_config == "configs/baseline.yaml"


def test_paid_keys_optional_and_required_on_use(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    s = Settings(_env_file=None)
    assert s.anthropic_api_key is None
    assert not s.tracing_enabled
    with pytest.raises(MissingSecretError, match="ANTHROPIC_API_KEY"):
        s.require_secret("anthropic_api_key")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    assert Settings(_env_file=None).require_secret("anthropic_api_key") == "sk-test"


def test_empty_langfuse_keys_disable_tracing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "")
    assert not Settings(_env_file=None).tracing_enabled
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-test")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-test")
    assert Settings(_env_file=None).tracing_enabled


def _base() -> dict[str, object]:
    return {
        "name": "t",
        "embedder": {"provider": "ollama", "model": "m", "dim": 8, "key": "m"},
        "llm": {"provider": "ollama", "model": "q"},
    }


def test_hybrid_requires_sparse() -> None:
    data = _base() | {"retrieval": {"mode": "hybrid"}}
    with pytest.raises(ValidationError, match="sparse"):
        AppConfig.model_validate(data)


def test_unknown_keys_rejected() -> None:
    with pytest.raises(ValidationError):
        AppConfig.model_validate(_base() | {"retrival": {}})


def test_reranker_needs_model() -> None:
    with pytest.raises(ValidationError, match="reranker.model"):
        AppConfig.model_validate(_base() | {"reranker": {"provider": "cohere"}})


def test_collection_name_validation() -> None:
    assert collection_name("bge_m3") == "chunks__bge_m3"
    with pytest.raises(ValueError):
        collection_name("BGE-M3")
