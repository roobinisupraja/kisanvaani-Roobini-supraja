"""Split citation sections into bounded, overlapping passages."""

import hashlib
import re
from dataclasses import dataclass

from backend.rag.document_loader import Section


@dataclass(frozen=True)
class Chunk:
    section: Section
    text: str
    digest: str


def chunk_sections(sections: list[Section], *, size: int = 700, overlap: int = 100) -> list[Chunk]:
    """Prefer paragraph, sentence and word boundaries, with overlap in characters."""
    if size < 100 or not 0 <= overlap < size // 2:
        raise ValueError("Chunk size must be at least 100 and overlap below half the size")
    chunks = []
    seen = set()
    for section in sections:
        body = section.text
        start = 0
        while start < len(body):
            end = min(start + size, len(body))
            if end < len(body):
                trailing = body[start + size // 2 : end]
                for pattern in (r"\n\n", r"[.!?।]\s", r"\s"):
                    boundaries = list(re.finditer(pattern, trailing))
                    if boundaries:
                        end = start + size // 2 + boundaries[-1].end()
                        break
            text = body[start:end].strip()
            if text:
                digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
                key = (section.document.doc_id, section.page, section.title, digest)
                if key not in seen:
                    seen.add(key)
                    chunks.append(Chunk(section, text, digest))
            if end == len(body):
                break
            next_start = end - overlap
            while next_start < end and next_start > start and not body[next_start - 1].isspace():
                next_start += 1
            start = next_start
    return chunks
