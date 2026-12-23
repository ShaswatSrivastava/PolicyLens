"""RAG service orchestrating ChromaDB ingestion and verified document retrieval."""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.ai.ingestion import (
    compute_sha256,
    extract_pdf_pages,
    ingest_pages_into_vector_store,
    normalize_text,
)
from app.ai.vector_store import ChromaVectorStore, get_vector_store
from app.core.config import BASE_DIR
from app.database.seed import export_knowledge_base_files

logger = logging.getLogger(__name__)


class RAGService:
    """Provides document ingestion, deduplication, and semantic retrieval via ChromaDB."""

    def __init__(self, vector_store: Optional[ChromaVectorStore] = None):
        self.vector_store = vector_store or get_vector_store()

    def ensure_seed_knowledge_base_ingested(self, db: Session) -> int:
        """Export verified scheme text files and ingest any unindexed files into ChromaDB."""
        kb_dir = BASE_DIR / "data" / "knowledge_base"
        exported = export_knowledge_base_files(kb_dir)
        ingested_count = 0
        for entry in exported:
            file_path = Path(entry["file_path"])
            raw_bytes = file_path.read_bytes()
            content_hash = compute_sha256(raw_bytes)
            text = normalize_text(raw_bytes.decode("utf-8"))
            res = ingest_pages_into_vector_store(
                db=db,
                pages=[(1, text)],
                document_name=entry["document_name"],
                source_url=entry["source_url"],
                content_hash=content_hash,
                scheme_id=entry["scheme_id"],
                file_path=str(file_path),
                language=entry["language"],
                vector_store=self.vector_store,
            )
            if res["status"] == "ingested":
                ingested_count += 1
        return ingested_count

    def ingest_pdf(
        self,
        db: Session,
        file_path: Path,
        document_name: str,
        source_url: str,
        scheme_id: Optional[str] = None,
        language: str = "en",
    ) -> Dict[str, Any]:
        """Extract pages from a validated PDF and ingest into ChromaDB."""
        raw_bytes = file_path.read_bytes()
        content_hash = compute_sha256(raw_bytes)
        pages = extract_pdf_pages(file_path)
        if not pages:
            raise ValueError("No readable text could be extracted from the uploaded PDF.")
        return ingest_pages_into_vector_store(
            db=db,
            pages=pages,
            document_name=document_name,
            source_url=source_url,
            content_hash=content_hash,
            scheme_id=scheme_id,
            file_path=str(file_path),
            language=language,
            vector_store=self.vector_store,
        )

    def ingest_text(
        self,
        db: Session,
        content: str,
        document_name: str,
        source_url: str,
        scheme_id: Optional[str] = None,
        language: str = "en",
    ) -> Dict[str, Any]:
        """Normalize and ingest plain text/markdown into ChromaDB."""
        cleaned = normalize_text(content)
        content_hash = compute_sha256(cleaned.encode("utf-8"))
        return ingest_pages_into_vector_store(
            db=db,
            pages=[(1, cleaned)],
            document_name=document_name,
            source_url=source_url,
            content_hash=content_hash,
            scheme_id=scheme_id,
            language=language,
            vector_store=self.vector_store,
        )

    def retrieve(
        self,
        query: str,
        k: int = 5,
        scheme_id: Optional[str] = None,
        min_score: float = 0.05,
        exclude_application_instructions: bool = False,
    ) -> List[Dict[str, Any]]:
        """Retrieve relevant scheme chunks from ChromaDB, optionally excluding application-only passages."""
        fetch_k = k * 2 if exclude_application_instructions else k
        results = self.vector_store.similarity_search(query=query, k=fetch_k, scheme_id=scheme_id)
        filtered = []
        for item in results:
            if item.get("score", 0.0) < min_score:
                continue
            if exclude_application_instructions:
                meta = item.get("metadata") or {}
                text_lower = (item.get("text") or "").lstrip().lower()
                if meta.get("section_type") == "application_instructions" or (
                    text_lower.startswith("application procedure:") and "eligibility" not in text_lower
                ):
                    continue
            filtered.append(item)
            if len(filtered) >= k:
                break
        return filtered
