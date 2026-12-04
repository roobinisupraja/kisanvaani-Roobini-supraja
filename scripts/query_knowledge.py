"""Retrieve citation-backed passages without generating an answer."""

import argparse
import json
import os
from dataclasses import asdict

from backend.rag.embeddings import embedding_from_environment
from backend.rag.rag_pipeline import retrieve_context
from backend.rag.retriever import Retriever
from backend.rag.vector_store import VectorStore


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--domain")
    parser.add_argument("--crop")
    parser.add_argument("--state")
    parser.add_argument("--source-language")
    parser.add_argument("--doc-id")
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--limit", type=int, default=4)
    parser.add_argument("--threshold", type=float, default=float(os.getenv("RAG_SCORE_THRESHOLD", "0.80")))
    args = parser.parse_args()
    store = VectorStore.from_environment()
    try:
        retriever = Retriever(store, embedding_from_environment(), threshold=args.threshold)
        result = retrieve_context(retriever, args.question, domain=args.domain, crop=args.crop, state=args.state,
                                  source_language=args.source_language, doc_id=args.doc_id, limit=args.limit,
                                  audit=args.audit)
        print(json.dumps(asdict(result), indent=2, ensure_ascii=True))
    finally:
        store.close()


if __name__ == "__main__":
    main()
