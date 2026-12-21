"""Parser output (frozen interface between parsers and the chunker). Owner: group B."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class Block(BaseModel):
    """A paragraph, list item, table row group or heading, in reading order."""

    model_config = ConfigDict(frozen=True)

    text: str
    page: int = Field(ge=1)  # 1-based; DOCX/MD without real pages use 1
    heading_level: int | None = Field(default=None, ge=1, le=6)  # set only for headings


class ParsedDocument(BaseModel):
    model_config = ConfigDict(frozen=True)

    title: str
    mime: str
    page_count: int = Field(ge=1)
    blocks: tuple[Block, ...]
