"""ChromaDB persistent vector store for verified government scheme documents."""

import logging
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

import chromadb

from app.ai.embeddings import get_embedder
from app.core.config import get_settings

logger = logging.getLogger(__name__)


class ChromaVectorStore:
    """Manages storage and similarity retrieval of scheme document chunks in ChromaDB."""

    def __init__(self, persist_dir: str, collection_name: str):
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(self.persist_dir))
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        self.embedder = get_embedder()

    def upsert_chunks(
        self,
        ids: List[str],
        texts: List[str],
        metadatas: List[Dict[str, Any]],
    ) -> int:
        """Compute multilingual embeddings and upsert document chunks into ChromaDB."""
        if not texts:
            return 0
        embeddings = self.embedder.embed_texts(texts)
        self.collection.upsert(
            ids=ids,
            documents=texts,
            embeddings=embeddings,
            metadatas=metadatas,
        )
        return len(texts)

    def similarity_search(
        self,
        query: str,
        k: int = 5,
        scheme_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Retrieve top-k relevant document chunks with distance scores and metadata."""
        if self.collection.count() == 0:
            return []
        query_embedding = self.embedder.embed_query(query)
        where_filter = {"scheme_id": scheme_id} if scheme_id else None
        top_k = min(k, self.collection.count())
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )
        docs = (results.get("documents") or [[]])[0]
        metas = (results.get("metadatas") or [[]])[0]
        dists = (results.get("distances") or [[]])[0]

        items: List[Dict[str, Any]] = []
        for doc_text, meta, dist in zip(docs, metas, dists):
            similarity = max(0.0, 1.0 - float(dist))
            items.append(
                {
                    "text": doc_text,
                    "metadata": meta or {},
                    "score": round(similarity, 4),
                }
            )
        return items

    def delete_by_content_hash(self, content_hash: str) -> None:
        """Remove all chunks belonging to a specific document hash (used for updates)."""
        self.collection.delete(where={"content_hash": content_hash})

    def count(self) -> int:
        """Return total number of indexed chunks in ChromaDB."""
        return self.collection.count()


@lru_cache
def get_vector_store() -> ChromaVectorStore:
    """Cached ChromaDB vector store instance."""
    settings = get_settings()
    return ChromaVectorStore(
        persist_dir=settings.CHROMA_PERSIST_DIR,
        collection_name=settings.CHROMA_COLLECTION_NAME,
    )
