"""Build the versioned index and return grounded retrieval results."""

from dataclasses import asdict, dataclass
from pathlib import Path

from backend.rag.chunker import chunk_sections
from backend.rag.document_loader import PACK_ROOT, load_document, read_manifest
from backend.rag.embeddings import Embedder
from backend.rag.retriever import Evidence, Retriever
from backend.rag.vector_store import VectorStore
from backend.shared.clock import EVALUATION_NOW


@dataclass(frozen=True)
class RetrievalResult:
    evidence: list[Evidence]
    sufficient_evidence: bool


def retrieve_context(retriever: Retriever, question: str, **filters) -> RetrievalResult:
    """Return source excerpts for the caller to use when drafting a grounded answer."""
    evidence = retriever.retrieve(question, **filters)
    return RetrievalResult(evidence=evidence, sufficient_evidence=bool(evidence))


def ingest_knowledge(store: VectorStore, embedder: Embedder, *, root: Path = PACK_ROOT,
                     chunk_size: int = 700, overlap: int = 100) -> dict:
    documents = read_manifest(root)
    today = EVALUATION_NOW.date()
    effective_dates = {document.doc_id: document.effective_from for document in documents}
    payloads = []
    summaries = []
    for document in documents:
        sections = load_document(root, document)
        active = document.effective_from <= today and (
            not document.superseded_by or effective_dates[document.superseded_by] > today
        )
        chunks = chunk_sections(sections, size=chunk_size, overlap=overlap)
        metadata = asdict(document)
        metadata.update(
            filename=document.filename, domains=list(document.domains), states=list(document.states),
            effective_from=document.effective_from.isoformat(), effective_day=document.effective_from.toordinal(),
            active=active, embedding=embedder.fingerprint,
        )
        payloads.extend(dict(metadata, text=chunk.text, page=chunk.section.page, section=chunk.section.title,
                             method=chunk.section.method, content_sha256=chunk.digest)
                        for chunk in chunks)
        summaries.append({"path": document.path, "language": document.language, "version": document.version,
                          "active": active, "chunks": len(chunks),
                          "ocr_pages": sorted({section.page for section in sections if section.method == "tesseract"})})
    if not payloads:
        raise ValueError("No chunks to index")
    return dict(store.synchronize(payloads, embedder), documents=summaries)
