"""Ingest the knowledge pack into Qdrant and print its indexing report."""

import argparse
import json
import os
from pathlib import Path

from backend.rag.document_loader import PACK_ROOT
from backend.rag.embeddings import embedding_from_environment
from backend.rag.rag_pipeline import ingest_knowledge
from backend.rag.vector_store import VectorStore


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=PACK_ROOT)
    parser.add_argument("--chunk-size", type=int, default=int(os.getenv("RAG_CHUNK_SIZE", "700")))
    parser.add_argument("--overlap", type=int, default=int(os.getenv("RAG_CHUNK_OVERLAP", "100")))
    args = parser.parse_args()
    store = VectorStore.from_environment()
    try:
        report = ingest_knowledge(store, embedding_from_environment(), root=args.source,
                                  chunk_size=args.chunk_size, overlap=args.overlap)
        print(json.dumps(report, indent=2, ensure_ascii=True))
    finally:
        store.close()


if __name__ == "__main__":
    main()
