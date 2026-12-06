"""Bind a verified subject to scoped agent execution."""

import os

from backend.agents.common import Context
from backend.database.assistant_queries import Database
from backend.images.observations import PhotoContext
from backend.orchestrator.state import Actor, Answer, Question
from backend.orchestrator.workflow import build_workflow
from backend.rag.embeddings import embedding_from_environment
from backend.rag.retriever import Retriever
from backend.rag.vector_store import VectorStore


class Orchestrator:
    def __init__(self, database: Database, retriever: Retriever | None, *, confidence: float = 0.80):
        if not 0 <= confidence <= 1:
            raise ValueError("ASSISTANT_MIN_CONFIDENCE must be between 0 and 1")
        self.database = database
        self.retriever = retriever
        self.workflow = build_workflow(confidence)

    @classmethod
    def from_environment(cls, database):
        confidence = float(os.getenv("ASSISTANT_MIN_CONFIDENCE", "0.80"))
        if os.getenv("ASSISTANT_RAG_ENABLED", "1") == "0":
            return cls(database, None, confidence=confidence)
        store = VectorStore.from_environment()
        try:
            retriever = Retriever(store, embedding_from_environment(),
                                  threshold=float(os.getenv("RAG_SCORE_THRESHOLD", "0.80")))
            return cls(database, retriever, confidence=confidence)
        except Exception:
            store.close()
            raise

    def ask(self, question: Question, verified_subject: str, *, photo: PhotoContext | None = None) -> Answer:
        with self.database.session(verified_subject) as (query, actor):
            context = Context(question, actor, query, self.retriever, photo=photo)
            return self.workflow.invoke({"question": question, "actor": actor}, context=context)["answer"]

    def ask_public(self, question: Question, *, photo: PhotoContext | None = None) -> Answer:
        actor = Actor(subject="", role="guest")
        with self.database.public_session() as query:
            context = Context(question, actor, query, self.retriever, photo=photo)
            return self.workflow.invoke({"question": question, "actor": actor}, context=context)["answer"]

    def close(self):
        if self.retriever:
            self.retriever.store.close()
