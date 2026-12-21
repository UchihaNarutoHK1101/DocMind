"""Dense and sparse embedders (task B4). Owner: group B.

Implementations to add behind these protocols, selected by ``AppConfig.embedder.provider``:
``ollama`` (bge-m3, default), ``fastembed``, ``openai`` (text-embedding-3-small),
``sentence_transformers`` (Vietnamese_Embedding, P1). Sparse: FastEmbed ``Qdrant/bm25``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Protocol

from docmind.config import EmbedderConfig, Settings, SparseConfig


class Embedder(Protocol):
    """Dense text embedder. Vectors are L2-normalised floats of length ``dim``."""

    @property
    def key(self) -> str:
        """Embedder key from config; names the Qdrant collection ``chunks__<key>``."""
        ...

    @property
    def dim(self) -> int: ...

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed passages for indexing (batched internally)."""
        ...

    def embed_query(self, text: str) -> list[float]:
        """Embed one search query (may use a different prefix than documents)."""
        ...


@dataclass(frozen=True)
class SparseVector:
    indices: list[int] = field(default_factory=list)
    values: list[float] = field(default_factory=list)


class SparseEncoder(Protocol):
    """BM25-style sparse encoder for the keyword half of hybrid search."""

    def embed_documents(self, texts: Sequence[str]) -> list[SparseVector]: ...

    def embed_query(self, text: str) -> SparseVector: ...


def build_embedder(cfg: EmbedderConfig, settings: Settings) -> Embedder:
    """Return the dense embedder for ``cfg.provider``."""
    raise NotImplementedError("B4")


def build_sparse_encoder(cfg: SparseConfig, settings: Settings) -> SparseEncoder:
    """Return the sparse encoder for ``cfg.provider``."""
    raise NotImplementedError("B4")
