"""recall@k, MRR, nDCG (task E3). Owner: group E.

Relevance follows ``eval/schemas.py``: a retrieved chunk is relevant to a gold reference when it
belongs to the referenced document and its page range overlaps one of the referenced pages.
When the reference has a ``quote``, the chunk must also contain it (after normalising case,
whitespace and table pipes). DOCX and Markdown documents have only page 1, so without the quote
every chunk of the document would count; the quote keeps the check at section level.

Each gold reference is counted once: a second chunk that matches an already-found reference
adds no gain. With R references and binary gains:

* recall@k = found references in the top k / R
* MRR = 1 / rank of the first relevant chunk (0 when none in the list)
* nDCG@k = DCG@k / IDCG@k, IDCG with min(R, k) gains at the top ranks
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass

from eval.schemas import RelevantRef


@dataclass(frozen=True)
class RetrievedChunk:
    """What the metrics need from a ranked search hit."""

    document: str  # external_id
    page_start: int
    page_end: int
    text: str

    @property
    def label(self) -> str:
        """``external_id#p<start>-<end>``, the ``ItemResult.retrieved`` format."""
        return f"{self.document}#p{self.page_start}-{self.page_end}"


_NORM = re.compile(r"[\s|]+")


def normalize(text: str) -> str:
    return _NORM.sub(" ", text.lower()).strip()


def matches(chunk: RetrievedChunk, ref: RelevantRef) -> bool:
    if chunk.document != ref.document:
        return False
    if not any(chunk.page_start <= p <= chunk.page_end for p in ref.pages):
        return False
    return ref.quote is None or normalize(ref.quote) in normalize(chunk.text)


def gains(ranked: Sequence[RetrievedChunk], refs: Sequence[RelevantRef]) -> list[int]:
    """Binary gain per rank: 1 when the chunk finds a reference not found earlier."""
    found: set[int] = set()
    out: list[int] = []
    for chunk in ranked:
        new = next((i for i, r in enumerate(refs) if i not in found and matches(chunk, r)), None)
        if new is None:
            out.append(0)
        else:
            found.add(new)
            out.append(1)
    return out


def recall_at_k(g: Sequence[int], n_refs: int, k: int) -> float:
    return sum(g[:k]) / n_refs if n_refs else 0.0


def mrr(g: Sequence[int]) -> float:
    return next((1.0 / (i + 1) for i, x in enumerate(g) if x), 0.0)


def ndcg_at_k(g: Sequence[int], n_refs: int, k: int) -> float:
    dcg = sum(x / math.log2(i + 2) for i, x in enumerate(g[:k]))
    idcg = sum(1.0 / math.log2(i + 2) for i in range(min(n_refs, k)))
    return dcg / idcg if idcg else 0.0


def retrieval_metrics(
    ranked: Sequence[RetrievedChunk], refs: Sequence[RelevantRef]
) -> dict[str, float]:
    g = gains(ranked, refs)
    n = len(refs)
    return {
        "recall@5": recall_at_k(g, n, 5),
        "recall@10": recall_at_k(g, n, 10),
        "mrr": mrr(g),
        "ndcg@10": ndcg_at_k(g, n, 10),
    }
