"""
Ciel — Semantic Vector Memory (Phase 11) — REAL Embeddings

Replaces token overlap permanently.
Uses sentence-transformers for real embeddings + ChromaDB for persistence.

"login security hole" MUST retrieve "authentication bypass vulnerability"
"""

from __future__ import annotations

import os
import time
import uuid

_CHROMADB_AVAILABLE = False
_SBERT_AVAILABLE = False

try:
    import chromadb
    _CHROMADB_AVAILABLE = True
except ImportError:
    pass

try:
    from sentence_transformers import SentenceTransformer
    _SBERT_AVAILABLE = True
except ImportError:
    pass

COLLECTION_NAME = "ciel_memory"
PERSIST_DIR = os.path.join(os.path.expanduser("~"), ".ciel_runtime", "vector_store")

# Lazy-loaded model and client
_model = None
_client = None
_collection = None


def _get_model():
    global _model
    if _model is None and _SBERT_AVAILABLE:
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model


def _get_collection():
    global _client, _collection
    if _collection is None and _CHROMADB_AVAILABLE:
        os.makedirs(PERSIST_DIR, exist_ok=True)
        _client = chromadb.PersistentClient(path=PERSIST_DIR)
        _collection = _client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
    return _collection


class VectorSearchResult:
    """Frozen search result."""
    __slots__ = ("query", "results", "similarity_scores", "provenance", "rationale")

    def __init__(self, query, results, similarity_scores, provenance, rationale):
        object.__setattr__(self, "query", query)
        object.__setattr__(self, "results", results)
        object.__setattr__(self, "similarity_scores", similarity_scores)
        object.__setattr__(self, "provenance", provenance)
        object.__setattr__(self, "rationale", rationale)

    def __setattr__(self, *_):
        raise AttributeError("VectorSearchResult is frozen.")


class VectorEngine:
    """Real semantic vector memory. Embeddings + ChromaDB."""

    @staticmethod
    def available() -> bool:
        return _CHROMADB_AVAILABLE and _SBERT_AVAILABLE

    @staticmethod
    def store(content: str, source: str = "", confidence: float = 1.0,
              metadata: dict | None = None) -> str:
        """Store content with real semantic embeddings."""
        if not VectorEngine.available():
            return f"vec-unavailable-{uuid.uuid4().hex[:8]}"

        collection = _get_collection()
        model = _get_model()

        # Dedup check
        existing = collection.query(
            query_embeddings=model.encode([content]).tolist(),
            n_results=1,
        )
        if existing["distances"] and existing["distances"][0]:
            if existing["distances"][0][0] < 0.05:  # Near-exact duplicate
                return existing["ids"][0][0]

        eid = f"vec-{uuid.uuid4().hex[:12]}"
        embedding = model.encode([content]).tolist()
        meta = {
            "source": source,
            "confidence": confidence,
            "timestamp": time.time(),
        }
        if metadata:
            meta.update({k: str(v) for k, v in metadata.items()})

        collection.add(
            ids=[eid],
            embeddings=embedding,
            documents=[content],
            metadatas=[meta],
        )
        return eid

    @staticmethod
    def search(query: str, top_k: int = 5, min_confidence: float = 0.0) -> VectorSearchResult:
        """Real semantic search. Synonyms and related concepts matched."""
        if not VectorEngine.available():
            return VectorSearchResult(
                query=query, results=[], similarity_scores=[], provenance=[],
                rationale="UNAVAILABLE: sentence-transformers or ChromaDB not installed.",
            )

        collection = _get_collection()
        model = _get_model()

        if collection.count() == 0:
            return VectorSearchResult(
                query=query, results=[], similarity_scores=[], provenance=[],
                rationale="REAL: Empty collection. No results.",
            )

        query_embedding = model.encode([query]).tolist()
        raw = collection.query(
            query_embeddings=query_embedding,
            n_results=min(top_k, collection.count()),
        )

        results = []
        scores = []
        sources = []

        for i, doc in enumerate(raw["documents"][0]):
            meta = raw["metadatas"][0][i]
            distance = raw["distances"][0][i] if raw["distances"] else 1.0
            similarity = max(0.0, 1.0 - distance)  # cosine distance → similarity
            conf = float(meta.get("confidence", 1.0))

            if conf < min_confidence:
                continue
            if similarity < 0.2:  # Too dissimilar
                continue

            results.append({
                "id": raw["ids"][0][i],
                "content": doc,
                "source": meta.get("source", ""),
                "confidence": conf,
                "similarity": round(similarity, 4),
            })
            scores.append(round(similarity, 4))
            src = meta.get("source", "")
            if src and src not in sources:
                sources.append(src)

        return VectorSearchResult(
            query=query, results=results, similarity_scores=scores,
            provenance=sources,
            rationale=f"REAL: Semantic search via all-MiniLM-L6-v2 + ChromaDB. "
                       f"{len(results)} results for '{query}'.",
        )

    @staticmethod
    def get_by_id(entry_id: str) -> dict | None:
        if not VectorEngine.available():
            return None
        collection = _get_collection()
        try:
            result = collection.get(ids=[entry_id])
            if result["documents"]:
                return {
                    "id": entry_id,
                    "content": result["documents"][0],
                    **result["metadatas"][0],
                }
        except Exception:
            pass
        return None

    @staticmethod
    def count() -> int:
        if not VectorEngine.available():
            return 0
        collection = _get_collection()
        return collection.count()

    @staticmethod
    def clear():
        """Clear for testing."""
        global _client, _collection
        if _CHROMADB_AVAILABLE and _client:
            try:
                _client.delete_collection(COLLECTION_NAME)
            except Exception:
                pass
            _collection = None
        import shutil
        if os.path.exists(PERSIST_DIR):
            shutil.rmtree(PERSIST_DIR, ignore_errors=True)
        _collection = None
        _client = None
