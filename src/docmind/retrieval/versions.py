"""Prefer the current version of a document when an older one is retrieved next to it.

Internal policies are re-issued every year and the old file often stays in the folder. Old
versions carry their year in the title ("Chính sách nghỉ phép năm 2025") while the current one
has a newer year or none ("Quy trình hoàn ứng chi phí"). Both match a question about the rule
equally well, so rerank scores alone pick the old one about as often as the new one.

Chunks with the same ``series`` (set at ingestion from the source's manifest) form a family;
without a series, documents whose titles are equal once years, parentheses and "năm" are removed
do. The series catches re-issues whose titles differ by more than the year ("Chính sách phúc lợi
2025" vs "Chính sách phúc lợi nhân viên 2026").
Within a family, chunks of the version the question is *not* about move behind the others
(stable, scores unchanged, so the refusal guard sees the same best score):

* no year in the question: everything but the newest version moves back;
* one year in the question: everything but that year's version moves back; a year newer than
  every dated title means the undated (current) one; no change when no such version was retrieved;
* two or more years, or comparison words ("so với", "thay đổi", "ngắn hơn"): the question
  compares versions, nothing moves.

A title without a year counts as the newest version of its family.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from docmind.types import Chunk, ScoredChunk

_YEAR = re.compile(r"\b(20\d{2})\b")
_PARENS = re.compile(r"\([^)]*\)")
_NOISE = re.compile(r"\bnăm\b|[^\w\s]")
# "so với 2025", "thay đổi thế nào", "ngắn hơn ... bao nhiêu": the question compares versions
_COMPARE = re.compile(r"so với|thay đổi|khác (gì|nhau|so)|(nhiều|ít|ngắn|dài|cao|thấp) hơn")
CURRENT = 10_000  # sort key for titles without a year


def family(title: str) -> str:
    """Title with years, parenthesised notes, "năm" and punctuation removed, lower-cased."""
    t = _PARENS.sub(" ", title.casefold())
    t = _YEAR.sub(" ", t)
    t = _NOISE.sub(" ", t)
    return " ".join(t.split())


def chunk_family(chunk: Chunk) -> str:
    return f"series:{chunk.series}" if chunk.series else family(chunk.title)


def title_year(title: str) -> int:
    years = [int(y) for y in _YEAR.findall(title)]
    return max(years) if years else CURRENT


def prefer_current(query: str, chunks: Sequence[ScoredChunk]) -> list[ScoredChunk]:
    keep, older = split_versions(query, chunks)
    return keep + older


def latest_only(query: str, chunks: Sequence[ScoredChunk]) -> list[ScoredChunk]:
    """Like ``prefer_current`` but the other versions are dropped, so the LLM never sees them."""
    return split_versions(query, chunks)[0]


def split_versions(
    query: str, chunks: Sequence[ScoredChunk]
) -> tuple[list[ScoredChunk], list[ScoredChunk]]:
    """(chunks to keep in order, chunks of versions the question is not about)."""
    asked = {int(y) for y in _YEAR.findall(query)}
    if len(asked) > 1 or _COMPARE.search(query.casefold()):
        return list(chunks), []
    years_by_family: dict[str, set[int]] = {}
    for sc in chunks:
        years_by_family.setdefault(chunk_family(sc.chunk), set()).add(title_year(sc.chunk.title))

    def wanted(sc: ScoredChunk) -> bool:
        years = years_by_family[chunk_family(sc.chunk)]
        if len(years) == 1:
            return True
        year = title_year(sc.chunk.title)
        if asked:
            (target,) = asked
            dated = {y for y in years if y != CURRENT}
            if target not in years and CURRENT in years and dated and target > max(dated):
                target = CURRENT  # "năm 2026" when the 2026 file has no year in its title
            return year == target if target in years else True
        return year == max(years)

    return [sc for sc in chunks if wanted(sc)], [sc for sc in chunks if not wanted(sc)]
