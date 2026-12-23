"""Document extraction, normalization, chunking, and deduplicated ingestion pipeline."""

import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.ai.vector_store import ChromaVectorStore, get_vector_store
from app.models.scheme import Scheme, SchemeDocument


def normalize_text(text: str) -> str:
    """Clean and normalize extracted English/Hindi text without stripping Unicode characters."""
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def compute_sha256(data: bytes) -> str:
    """Compute SHA-256 hex digest for deduplication."""
    return hashlib.sha256(data).hexdigest()


def extract_pdf_pages(file_path: Path) -> List[Tuple[int, str]]:
    """Extract cleaned text per page from a PDF file."""
    reader = PdfReader(str(file_path))
    pages: List[Tuple[int, str]] = []
    for idx, page in enumerate(reader.pages, start=1):
        raw_text = page.extract_text() or ""
        cleaned = normalize_text(raw_text)
        if cleaned:
            pages.append((idx, cleaned))
    return pages


def ingest_pages_into_vector_store(
    db: Session,
    pages: List[Tuple[int, str]],
    document_name: str,
    source_url: str,
    content_hash: str,
    scheme_id: Optional[str] = None,
    file_path: Optional[str] = None,
    language: str = "en",
    vector_store: Optional[ChromaVectorStore] = None,
) -> Dict[str, Any]:
    """Chunk, embed, and store pages in ChromaDB while recording metadata in SQL."""
    existing = db.query(SchemeDocument).filter(SchemeDocument.content_hash == content_hash).first()
    if existing:
        return {
            "status": "duplicate_skipped",
            "document_id": existing.id,
            "document_name": existing.document_name,
            "chunk_count": existing.chunk_count,
            "content_hash": existing.content_hash,
            "message": "Document with identical content is already indexed.",
        }

    scheme_name = ""
    if scheme_id:
        scheme = db.query(Scheme).filter(Scheme.id == scheme_id).first()
        if scheme:
            scheme_name = scheme.name

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=750,
        chunk_overlap=120,
        separators=["\n\n", "\n", "। ", ". ", " ", ""],
    )

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    chunk_ids: List[str] = []
    chunk_texts: List[str] = []
    chunk_metas: List[Dict[str, Any]] = []

    chunk_index = 0
    for page_num, page_text in pages:
        chunks = splitter.split_text(page_text)
        for chunk in chunks:
            lower_chunk = chunk.lower()
            if "[application_instructions]" in lower_chunk or (
                lower_chunk.lstrip().startswith("application procedure:")
                and "[eligibility_criteria]" not in lower_chunk
            ):
                section_type = "application_instructions"
            elif "[eligibility_criteria]" in lower_chunk or "eligibility summary" in lower_chunk or "exclusion criteria" in lower_chunk:
                section_type = "eligibility_criteria"
            else:
                section_type = "overview"

            chunk_ids.append(f"{content_hash[:16]}_p{page_num}_c{chunk_index}")
            chunk_texts.append(chunk)
            chunk_metas.append(
                {
                    "scheme_id": scheme_id or "GENERAL",
                    "scheme_name": scheme_name or document_name,
                    "document_name": document_name,
                    "source_url": source_url,
                    "page_number": page_num,
                    "section_type": section_type,
                    "last_verified_at": now_iso,
                    "language": language,
                    "content_hash": content_hash,
                }
            )
            chunk_index += 1

    store = vector_store or get_vector_store()
    inserted_count = store.upsert_chunks(chunk_ids, chunk_texts, chunk_metas)

    doc_record = SchemeDocument(
        scheme_id=scheme_id,
        document_name=document_name,
        source_url=source_url,
        file_path=file_path,
        content_hash=content_hash,
        chunk_count=inserted_count,
        language=language,
    )
    db.add(doc_record)
    db.commit()
    db.refresh(doc_record)

    return {
        "status": "ingested",
        "document_id": doc_record.id,
        "document_name": doc_record.document_name,
        "chunk_count": inserted_count,
        "content_hash": content_hash,
        "message": f"Successfully indexed {inserted_count} chunks into ChromaDB.",
    }
