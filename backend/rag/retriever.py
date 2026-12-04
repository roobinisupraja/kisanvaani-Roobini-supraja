"""Search indexed evidence and return citations from source metadata."""

from dataclasses import dataclass

from backend.rag.document_loader import clean_text
from backend.rag.embeddings import Embedder
from backend.rag.vector_store import VectorStore
from backend.shared.clock import EVALUATION_NOW


@dataclass(frozen=True)
class Citation:
    path: str
    filename: str
    document_id: str
    title: str
    page: int | None
    section: str
    version: int
    language: str
    effective_from: str
    method: str
    active: bool


@dataclass(frozen=True)
class Evidence:
    text: str
    citation: Citation
    score: float


class Retriever:
    def __init__(self, store: VectorStore, embedder: Embedder, *, threshold: float = 0.80):
        if not 0 <= threshold <= 1:
            raise ValueError("Relevance threshold must be between 0 and 1")
        self.store = store
        self.embedder = embedder
        self.threshold = threshold

    def retrieve(self, question: str, *, domain: str | None = None, state: str | None = None,
                 crop: str | None = None, source_language: str | None = None, doc_id: str | None = None,
                 limit: int = 4, audit: bool = False) -> list[Evidence]:
        query = clean_text(question)
        if not query or not any(char.isalnum() for char in query):
            return []
        if not 1 <= limit <= 25:
            raise ValueError("Retrieval limit must be between 1 and 25")
        vector, = self.embedder.encode([query], query=True)
        points = self.store.search(
            vector, fingerprint=self.embedder.fingerprint, as_of=EVALUATION_NOW.date(),
            threshold=self.threshold, limit=limit, audit=audit, domain=domain, state=state, crop=crop,
            language=source_language, doc_id=doc_id,
        )
        evidence = []
        for point in points:
            data = point.payload
            if data is None:
                raise ValueError("Qdrant returned a point without citation metadata")
            citation = Citation(data["path"], data["filename"], data["doc_id"], data["title"],
                                data["page"], data["section"], data["version"], data["language"],
                                data["effective_from"], data["method"], data["active"])
            evidence.append(Evidence(data["text"], citation, point.score))
        return evidence
