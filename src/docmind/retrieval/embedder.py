"""Dense and sparse embedders (task B4). Owner: group B.

Implementations behind these protocols, selected by ``AppConfig.embedder.provider``:
``ollama`` (bge-m3, default), ``fastembed``, ``openai`` (text-embedding-3-small, paid),
``sentence_transformers`` (Vietnamese_Embedding, P1, needs the ``local`` extra). Sparse:
FastEmbed ``Qdrant/bm25``. Model names come from the YAML config only.

Heavy client libraries are imported lazily so that importing this module stays cheap and the
unit tests need neither a model download nor a running Ollama.
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

from docmind.config import EmbedderConfig, Settings, SparseConfig

log = logging.getLogger(__name__)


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


class EmbeddingError(RuntimeError):
    """The embedding backend failed or returned something unexpected."""


def l2_normalize(vec: Sequence[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vec))
    if norm == 0.0:
        return [float(x) for x in vec]
    return [float(x) / norm for x in vec]


def _batches(items: Sequence[str], size: int) -> Iterable[Sequence[str]]:
    for i in range(0, len(items), size):
        yield items[i : i + size]


class _BatchedEmbedder:
    """Shared batching, prefixing, normalisation and dimension check."""

    def __init__(self, cfg: EmbedderConfig) -> None:
        self.cfg = cfg

    @property
    def key(self) -> str:
        return self.cfg.key

    @property
    def dim(self) -> int:
        return self.cfg.dim

    def _embed_batch(self, texts: Sequence[str]) -> list[list[float]]:
        raise NotImplementedError

    def _embed(self, texts: Sequence[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for batch in _batches(texts, self.cfg.batch_size):
            vectors = self._embed_batch(batch)
            if len(vectors) != len(batch):
                raise EmbeddingError(f"expected {len(batch)} vectors, got {len(vectors)}")
            for v in vectors:
                if len(v) != self.dim:
                    raise EmbeddingError(
                        f"{self.cfg.model} returned dim {len(v)}, config says {self.dim}"
                    )
                out.append(l2_normalize(v))
        return out

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return self._embed([self.cfg.document_prefix + t for t in texts])

    def embed_query(self, text: str) -> list[float]:
        return self._embed([self.cfg.query_prefix + text])[0]


class OllamaEmbedder(_BatchedEmbedder):
    """``POST {OLLAMA_BASE_URL}/api/embed`` (bge-m3 by default). Retries transient errors."""

    def __init__(
        self,
        cfg: EmbedderConfig,
        base_url: str,
        client: httpx.Client | None = None,
        retries: int = 3,
        timeout_s: float = 120.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        super().__init__(cfg)
        self.base_url = base_url.rstrip("/")
        self.client = client or httpx.Client(timeout=timeout_s)
        self.retries = retries
        self._sleep = sleep

    def _embed_batch(self, texts: Sequence[str]) -> list[list[float]]:
        body = {"model": self.cfg.model, "input": list(texts), "truncate": True}
        last: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                resp = self.client.post(f"{self.base_url}/api/embed", json=body)
                if resp.status_code == 404:
                    raise EmbeddingError(
                        f"Ollama model {self.cfg.model!r} not found; run `ollama pull "
                        f"{self.cfg.model}` ({resp.text[:200]})"
                    )
                resp.raise_for_status()
                data = resp.json()
                vectors = data.get("embeddings")
                if not isinstance(vectors, list):
                    raise EmbeddingError(f"unexpected Ollama response: {str(data)[:200]}")
                return [[float(x) for x in v] for v in vectors]
            except EmbeddingError:
                raise
            except (httpx.TransportError, httpx.HTTPStatusError) as exc:
                last = exc
                if attempt < self.retries:
                    delay = 0.5 * 2**attempt
                    log.warning("ollama embed failed (%s), retrying in %.1fs", exc, delay)
                    self._sleep(delay)
        raise EmbeddingError(f"Ollama embed failed at {self.base_url}: {last}") from last


class FastEmbedEmbedder(_BatchedEmbedder):
    """FastEmbed ONNX model, CPU, cached in ``HF_HOME``."""

    def __init__(self, cfg: EmbedderConfig, cache_dir: str) -> None:
        super().__init__(cfg)
        from fastembed import TextEmbedding

        self.model = TextEmbedding(model_name=cfg.model, cache_dir=cache_dir)

    def _embed_batch(self, texts: Sequence[str]) -> list[list[float]]:
        return [v.tolist() for v in self.model.embed(list(texts), batch_size=len(texts))]


class OpenAIEmbedder(_BatchedEmbedder):
    """OpenAI embeddings API (paid, ``configs/api.yaml``)."""

    def __init__(self, cfg: EmbedderConfig, api_key: str) -> None:
        super().__init__(cfg)
        from openai import OpenAI

        self.client = OpenAI(api_key=api_key)

    def _embed_batch(self, texts: Sequence[str]) -> list[list[float]]:
        resp = self.client.embeddings.create(model=self.cfg.model, input=list(texts))
        return [list(d.embedding) for d in sorted(resp.data, key=lambda d: d.index)]


class SentenceTransformersEmbedder(_BatchedEmbedder):
    """sentence-transformers model (P1; ``uv sync --extra local``)."""

    def __init__(self, cfg: EmbedderConfig, cache_dir: str) -> None:
        super().__init__(cfg)
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:  # pragma: no cover - optional extra
            raise EmbeddingError("install the 'local' extra: uv sync --extra local") from exc
        self.model: Any = SentenceTransformer(cfg.model, cache_folder=cache_dir)

    def _embed_batch(self, texts: Sequence[str]) -> list[list[float]]:
        vectors = self.model.encode(list(texts), normalize_embeddings=True)
        return [[float(x) for x in v] for v in vectors]


class FastEmbedSparseEncoder:
    """FastEmbed BM25 (``Qdrant/bm25``): term frequencies here, IDF applied by Qdrant
    (the ``bm25`` sparse vector uses ``Modifier.IDF``)."""

    def __init__(self, cfg: SparseConfig, cache_dir: str) -> None:
        from fastembed import SparseTextEmbedding

        self.model = SparseTextEmbedding(model_name=cfg.model, cache_dir=cache_dir)

    @staticmethod
    def _convert(emb: Any) -> SparseVector:
        return SparseVector(
            indices=[int(i) for i in emb.indices], values=[float(v) for v in emb.values]
        )

    def embed_documents(self, texts: Sequence[str]) -> list[SparseVector]:
        return [self._convert(e) for e in self.model.embed(list(texts))]

    def embed_query(self, text: str) -> SparseVector:
        return self._convert(next(iter(self.model.query_embed(text))))


def build_embedder(cfg: EmbedderConfig, settings: Settings) -> Embedder:
    """Return the dense embedder for ``cfg.provider``."""
    if cfg.provider == "ollama":
        return OllamaEmbedder(cfg, settings.ollama_base_url)
    if cfg.provider == "fastembed":
        return FastEmbedEmbedder(cfg, settings.hf_home)
    if cfg.provider == "openai":
        return OpenAIEmbedder(cfg, settings.require_secret("openai_api_key"))
    if cfg.provider == "sentence_transformers":
        return SentenceTransformersEmbedder(cfg, settings.hf_home)
    raise ValueError(f"unknown embedder provider: {cfg.provider}")


def build_sparse_encoder(cfg: SparseConfig, settings: Settings) -> SparseEncoder:
    """Return the sparse encoder for ``cfg.provider``."""
    if cfg.provider == "fastembed":
        return FastEmbedSparseEncoder(cfg, settings.hf_home)
    raise ValueError(f"unknown sparse provider: {cfg.provider}")
