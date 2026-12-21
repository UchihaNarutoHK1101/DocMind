"""Helpers to seed a throwaway Qdrant collection with the production layout (dense + bm25)."""

import random
import uuid
from collections.abc import Sequence

from qdrant_client import QdrantClient, models

from docmind.retrieval.qdrant_schema import (
    DENSE_VECTOR,
    PAYLOAD_INDEXES,
    SPARSE_VECTOR,
    chunk_payload,
    sparse_vectors_config,
    vectors_config,
)
from docmind.types import Chunk, make_chunk_id, sha256_hex

DIM = 8


def make_chunk(text: str, dept: int | None, title: str = "doc") -> Chunk:
    doc = uuid.uuid4()
    return Chunk(
        chunk_id=make_chunk_id(doc, 1, 0), document_id=doc, ord=0, doc_version=1, title=title,
        department_id=dept, visibility="public" if dept is None else "department",
        page_start=1, page_end=1, text=text, token_count=len(text.split()),
        content_hash=sha256_hex(text),
    )  # fmt: skip


def create_collection(client: QdrantClient, name: str, dim: int = DIM) -> None:
    client.create_collection(
        name, vectors_config=vectors_config(dim), sparse_vectors_config=sparse_vectors_config()
    )
    for field, schema in PAYLOAD_INDEXES.items():
        client.create_payload_index(name, field, schema)


def upsert(
    client: QdrantClient,
    name: str,
    chunks: Sequence[Chunk],
    dense: Sequence[Sequence[float]],
    sparse: Sequence[tuple[list[int], list[float]]],
) -> None:
    client.upsert(
        name,
        [
            models.PointStruct(
                id=str(ch.chunk_id),
                vector={
                    DENSE_VECTOR: list(d),
                    SPARSE_VECTOR: models.SparseVector(indices=s[0], values=s[1]),
                },
                payload=chunk_payload(ch),
            )
            for ch, d, s in zip(chunks, dense, sparse, strict=True)
        ],
        wait=True,
    )


def random_dense(rng: random.Random, dim: int = DIM) -> list[float]:
    return [rng.uniform(-1.0, 1.0) for _ in range(dim)]


def random_sparse(rng: random.Random, vocab: int = 50, n: int = 4) -> tuple[list[int], list[float]]:
    idx = sorted(rng.sample(range(vocab), n))
    return idx, [rng.uniform(0.5, 2.0) for _ in idx]
