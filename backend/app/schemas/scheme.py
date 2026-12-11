"""Scheme and RequiredDocument Pydantic schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict


class RequiredDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    scheme_id: str
    document_name: str
    document_name_hi: str
    description: str
    is_mandatory: bool
    condition_note: Optional[str] = None


class EligibilityRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    scheme_id: str
    rule_definition: Dict[str, Any]
    rule_source: str
    verification_status: str
    last_verified_at: datetime


class SchemeSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    name_hi: str
    short_description: str
    short_description_hi: str
    department: str
    government_level: str
    state_name: str
    category: str
    benefit_type: str
    target_beneficiaries: str
    benefits: str
    benefits_hi: str
    eligibility_summary: str
    eligibility_summary_hi: str
    official_url: str
    status: str
    is_featured: bool
    last_verified_at: datetime
    required_documents: List[RequiredDocumentOut] = []


class SchemeDetailOut(SchemeSummaryOut):
    description: str
    description_hi: str
    exclusion_summary: List[str]
    application_process: List[str]
    important_dates: str
    eligibility_rule: Optional[EligibilityRuleOut] = None
    related_schemes: List[SchemeSummaryOut] = []


class LiveGovSearchHit(BaseModel):
    title: str
    official_url: str
    domain: str
    snippet: str
    raw_text_for_ingest: str = ""
    verified_domain: bool = True


class SchemeSearchResponse(BaseModel):
    total: int
    schemes: List[SchemeSummaryOut]
    live_gov_results: List[LiveGovSearchHit] = []
    live_search_mode: Optional[str] = None


class BulkImportResponse(BaseModel):
    source_name: str
    total_rows: int
    imported_count: int
    skipped_count: int
    failed_count: int
    total_chunks_indexed: int
    total_schemes_in_db: int
    total_kb_docs_in_db: int
    items: List[Dict[str, Any]] = []


class CrawlerSyncRequest(BaseModel):
    urls: Optional[List[str]] = None
    category_hint: Optional[str] = None
    state_hint: Optional[str] = None
    limit: int = 5


class CatalogStatsResponse(BaseModel):
    total_schemes: int
    central_schemes: int
    state_schemes: int
    states_covered: List[str]
    categories: List[str]
    total_kb_documents: int
    chroma_chunks: int


class SchemeIngestRequest(BaseModel):
    source_url: Optional[str] = None
    raw_text: Optional[str] = None
    scheme_id: Optional[str] = None
    category: Optional[str] = None
    government_level: Optional[str] = None
    state_name: Optional[str] = None
    language: str = "en"


class SchemeIngestResponse(BaseModel):
    scheme_id: str
    name: str
    verification_status: str
    rules_count: int
    documents_count: int
    chunks_indexed: int
    parser_mode: str  # "gemini_structured" | "heuristic_fallback"
    message: str
