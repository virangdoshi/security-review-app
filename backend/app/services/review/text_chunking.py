"""
Overlap-aware text chunker.

Replaces the silent ``content[:8000]`` / ``content[:15000]`` truncations that
previously lived inside the analyzers. The goal is simple:

- Never silently drop document tail content.
- Produce chunks with stable ids so findings can cite them.
- Record char offsets so a reviewer UI can highlight the source span.

This chunker is intentionally dumb: paragraph-aware boundary preference,
character-based size limits, no tokenizer dependency. Callers that know
their tokenizer can pass a ``size_tokens`` hint which is converted to a
conservative char estimate (chars ~= 3.5 * tokens for English).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


_DEFAULT_CHUNK_CHARS = 18_000  # ~= 5k tokens for English prose
_DEFAULT_OVERLAP_CHARS = 1_500  # ~= 400 tokens


@dataclass(frozen=True)
class Chunk:
    """A contiguous slice of the source document.

    Attributes:
        id: Stable id of the form ``<doc_id>:c<index>``.
        index: 0-based position in the chunk list.
        text: The actual chunk text.
        char_start: Inclusive char offset in the original document.
        char_end: Exclusive char offset in the original document.
        doc_id: The originating document id (may be ``None`` for ad-hoc content).
    """

    id: str
    index: int
    text: str
    char_start: int
    char_end: int
    doc_id: Optional[str] = None
    metadata: dict = field(default_factory=dict)


def _pick_boundary(text: str, hard_end: int, soft_start: int) -> int:
    """Prefer a paragraph/sentence boundary inside ``[soft_start, hard_end]``.

    Falls back to ``hard_end`` if no good boundary is found.
    """
    window = text[soft_start:hard_end]
    for sep in ("\n\n", "\n", ". ", "? ", "! "):
        idx = window.rfind(sep)
        if idx != -1:
            return soft_start + idx + len(sep)
    return hard_end


def chunk_document(
    content: str,
    *,
    doc_id: Optional[str] = None,
    size_chars: int = _DEFAULT_CHUNK_CHARS,
    overlap_chars: int = _DEFAULT_OVERLAP_CHARS,
    size_tokens: Optional[int] = None,
    overlap_tokens: Optional[int] = None,
) -> List[Chunk]:
    """Split ``content`` into overlapping chunks.

    Args:
        content: The full document text. Not truncated.
        doc_id: Optional id used to derive stable chunk ids.
        size_chars: Target chunk size in chars.
        overlap_chars: Overlap between adjacent chunks.
        size_tokens / overlap_tokens: If provided, converted to chars via
            an English-prose heuristic (~= 3.5 chars per token).

    Returns:
        Non-empty list of :class:`Chunk`. A short document produces one chunk.
    """
    if size_tokens is not None:
        size_chars = max(int(size_tokens * 3.5), 1_000)
    if overlap_tokens is not None:
        overlap_chars = max(int(overlap_tokens * 3.5), 200)

    if size_chars <= 0:
        raise ValueError("size_chars must be positive")
    if overlap_chars < 0 or overlap_chars >= size_chars:
        raise ValueError("overlap_chars must be in [0, size_chars)")

    if not content:
        return []

    chunks: List[Chunk] = []
    n = len(content)

    # Short documents: single chunk, no splitting.
    if n <= size_chars:
        cid = f"{doc_id or 'doc'}:c0"
        return [Chunk(id=cid, index=0, text=content, char_start=0, char_end=n, doc_id=doc_id)]

    step = size_chars - overlap_chars
    pos = 0
    index = 0
    while pos < n:
        hard_end = min(pos + size_chars, n)
        if hard_end < n:
            # Look for a paragraph/sentence boundary in the last 20% of the chunk.
            soft_start = pos + int(size_chars * 0.8)
            end = _pick_boundary(content, hard_end, soft_start)
        else:
            end = hard_end

        text = content[pos:end]
        if text.strip():
            cid = f"{doc_id or 'doc'}:c{index}"
            chunks.append(
                Chunk(
                    id=cid,
                    index=index,
                    text=text,
                    char_start=pos,
                    char_end=end,
                    doc_id=doc_id,
                )
            )
            index += 1

        if end >= n:
            break
        pos = max(end - overlap_chars, pos + step)

    return chunks
