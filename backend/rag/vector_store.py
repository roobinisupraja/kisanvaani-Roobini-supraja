"""Qdrant persistence and metadata filtering for the dedicated knowledge collection."""

import json
import os
from datetime import date
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models

DEFAULT_COLLECTION = "kisanvaani_knowledge"
INDEX_FIELDS = {
    "domains": models.PayloadSchemaType.KEYWORD,
    "states": models.PayloadSchemaType.KEYWORD,
    "language": models.PayloadSchemaType.KEYWORD,
    "doc_id": models.PayloadSchemaType.KEYWORD,
    "crop": models.PayloadSchemaType.KEYWORD,
    "active": models.PayloadSchemaType.BOOL,
    "embedding": models.PayloadSchemaType.KEYWORD,
    "effective_day": models.PayloadSchemaType.INTEGER,
}


def match(key: str, value: str | bool):
    return models.FieldCondition(key=key, match=models.MatchValue(value=value))


class VectorStore:
    def __init__(self, client: QdrantClient, collection: str = DEFAULT_COLLECTION, *, remote=False):
        self.client = client
        self.collection = collection
        self.remote = remote

    @classmethod
    def from_environment(cls):
        collection = os.getenv("QDRANT_COLLECTION", DEFAULT_COLLECTION)
        local = os.getenv("QDRANT_LOCAL_PATH")
        if local:
            return cls(QdrantClient(path=local), collection)
        return cls(QdrantClient(url=os.getenv("QDRANT_URL", "http://127.0.0.1:6333"),
                                api_key=os.getenv("QDRANT_API_KEY") or None, timeout=30),
                   collection, remote=True)

    def ensure(self, dimension: int) -> None:
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                self.collection, vectors_config=models.VectorParams(size=dimension, distance=models.Distance.COSINE)
            )
        info = self.client.get_collection(self.collection)
        vectors = info.config.params.vectors
        if not isinstance(vectors, models.VectorParams) or vectors.size != dimension or vectors.distance != models.Distance.COSINE:
            raise ValueError("Knowledge collection uses a different vector configuration; choose a new collection")
        if self.remote:
            for field, schema in INDEX_FIELDS.items():
                if field not in info.payload_schema:
                    self.client.create_payload_index(self.collection, field, schema, wait=True)

    def payloads(self):
        offset = None
        while True:
            points, offset = self.client.scroll(self.collection, limit=256, offset=offset, with_vectors=False)
            yield from points
            if offset is None:
                break

    def synchronize(self, payloads: list[dict[str, Any]], embedder) -> dict[str, int]:
        """Upsert new content, then prune outdated points from this dedicated collection."""
        self.ensure(embedder.dimension)
        previous = {str(point.id) for point in self.payloads()}
        desired = {}
        for payload in payloads:
            identity = json.dumps(payload, sort_keys=True, ensure_ascii=False)
            desired[str(uuid5(NAMESPACE_URL, identity))] = payload
        new = [(key, payload) for key, payload in desired.items() if key not in previous]
        points = []
        for offset in range(0, len(new), 32):
            batch = new[offset:offset + 32]
            vectors = embedder.encode([f"{p['title']}\n{p['section']}\n{p['text']}" for _, p in batch])
            points.extend(models.PointStruct(id=key, vector=vector, payload=payload)
                          for (key, payload), vector in zip(batch, vectors, strict=True))
        for offset in range(0, len(points), 32):
            self.client.upsert(self.collection, points[offset:offset + 32], wait=True)
        stale = sorted(previous - desired.keys())
        for offset in range(0, len(stale), 256):
            self.client.delete(self.collection, models.PointIdsList(points=stale[offset:offset + 256]), wait=True)
        return {"stored": len(desired), "inserted": len(new), "unchanged": len(desired) - len(new),
                "removed": len(stale)}

    def search(self, vector, *, fingerprint: str, as_of: date, threshold: float, limit: int, audit: bool,
               domain: str | None = None, state: str | None = None, crop: str | None = None,
               language: str | None = None, doc_id: str | None = None):
        conditions = [match("embedding", fingerprint)]
        if not audit:
            conditions.extend([
                match("active", True),
                models.FieldCondition(key="effective_day", range=models.Range(lte=as_of.toordinal())),
            ])
        conditions.extend(match(key, value) for key, value in
                          (("domains", domain), ("crop", crop), ("language", language), ("doc_id", doc_id))
                          if value)
        if state:
            conditions.append(models.FieldCondition(key="states", match=models.MatchAny(any=[state, "ALL"])))
        return self.client.query_points(
            self.collection, query=vector, query_filter=models.Filter(must=conditions),
            score_threshold=threshold, limit=limit, with_payload=True,
        ).points

    def close(self) -> None:
        self.client.close()
