"""Common evidence constructors for specialists."""

from dataclasses import dataclass
from datetime import date, datetime

from backend.database.assistant_queries import Queries
from backend.images.observations import PhotoContext
from backend.orchestrator.state import Actor, AgentResult, Evidence, Question, Source
from backend.rag.retriever import Retriever
from backend.safety.evidence_validator import knowledge_manifest


@dataclass
class Context:
    ask: Question
    actor: Actor
    query: Queries
    rag: Retriever | None
    order_reference: str | None = None
    photo: PhotoContext | None = None


def records(table: str, rows: list[dict], *, key: str | None = None, owner: str | None = None):
    evidence = []
    for row in rows:
        dated = next((value for value in row.values() if isinstance(value, (datetime, date))), None)
        evidence.append(Evidence(source=Source(path=f"structured/{table}.csv",
                                               date=dated, record=str(row[key]) if key else None),
                                 facts=row, owner=owner))
    return evidence


PUBLIC_DOCUMENTS = frozenset({
    "KB-COOP-SAFE-EN", "KB-CROP-COT-EN", "KB-CROP-PAD-EN", "KB-CROP-SOY-HI", "KB-SCH-DRIP-2026",
})


def documents(ctx: Context, domain: str, *, query: str | None = None, **filters):
    if ctx.rag is None:
        return []
    evidence = []
    for item in ctx.rag.retrieve(query or ctx.ask.text, domain=domain, limit=3, **filters):
        citation = item.citation
        if ctx.actor.role == "guest" and citation.document_id not in PUBLIC_DOCUMENTS:
            continue
        if filters.get("audit") and (citation.active or citation.method != "tesseract"):
            continue
        evidence.append(Evidence(source=Source(path=citation.path, date=citation.effective_from,
                                               record=citation.document_id, page=citation.page,
                                               section=citation.section, version=citation.version),
                                 score=item.score))
    return evidence


def policy(ctx: Context, domain: str, doc_id: str):
    document = knowledge_manifest()[doc_id]
    return documents(ctx, domain, doc_id=doc_id, query=document.title)[:1]


def grounded(domain, evidence, message="facts", status="answer"):
    if not evidence:
        return AgentResult(domain=domain, status="escalate", message="missing_evidence")
    return AgentResult(domain=domain, status=status, message=message, evidence=evidence)
