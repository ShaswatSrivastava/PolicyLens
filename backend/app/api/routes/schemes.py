"""Government Scheme discovery, filtering, search, and detail endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.ai.ingestion import extract_pdf_pages
from app.ai.vector_store import get_vector_store
from app.api.deps import get_current_user, get_current_user_optional
from app.database.connection import get_db
from app.models.scheme import Scheme, SchemeDocument
from app.models.user import User
from app.schemas.scheme import (
    BulkImportResponse,
    CatalogStatsResponse,
    CrawlerSyncRequest,
    LiveGovSearchHit,
    SchemeDetailOut,
    SchemeIngestRequest,
    SchemeIngestResponse,
    SchemeSearchResponse,
    SchemeSummaryOut,
)
from app.services.document_service import save_validated_pdf
from app.services.gov_search_service import GovSearchService, is_trusted_gov_domain
from app.services.scheduler_service import get_scheduler_status
from app.services.scheme_crawler import SchemeCrawler
from app.services.scheme_ingestor import SchemeIngestor
from app.services.scheme_service import (
    get_related_schemes,
    list_and_search_schemes,
    record_scheme_view,
)
from app.services.translation_service import TranslationService, normalize_lang

router = APIRouter(prefix="/schemes", tags=["Schemes"])


def _localize_summary(
    db: Session, scheme: Scheme, lang: str, translator: TranslationService
) -> SchemeSummaryOut:
    out = SchemeSummaryOut.model_validate(scheme)
    if lang not in ("en", "hi"):
        loc = translator.get_localized_scheme(db, scheme, lang)
        out.name = loc["name"]
        out.short_description = loc["short_description"]
        out.benefits = loc["benefits"]
        out.eligibility_summary = loc["eligibility_summary"]
    elif lang == "hi":
        out.name = scheme.name_hi
        out.short_description = scheme.short_description_hi
        out.benefits = scheme.benefits_hi
        out.eligibility_summary = scheme.eligibility_summary_hi
    return out


@router.get("", response_model=SchemeSearchResponse)
def list_schemes(
    q: Optional[str] = Query(default=None, description="Keyword or natural-language search"),
    state: Optional[str] = Query(default=None),
    government_level: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    occupation: Optional[str] = Query(default=None),
    benefit_type: Optional[str] = Query(default=None),
    featured: bool = Query(default=False),
    lang: str = Query(default="en"),
    db: Session = Depends(get_db),
):
    """List and filter verified Indian government schemes."""
    schemes = list_and_search_schemes(
        db=db,
        q=q,
        state=state,
        government_level=government_level,
        category=category,
        occupation=occupation,
        benefit_type=benefit_type,
        featured_only=featured,
    )
    norm_lang = normalize_lang(lang)
    translator = TranslationService()
    live_hits = []
    live_mode = None
    if q and q.strip() and not schemes:
        gov_res = GovSearchService().search_official_sources(q.strip(), max_results=4)
        live_hits = [LiveGovSearchHit(**h) for h in gov_res.get("results", [])]
        live_mode = gov_res.get("search_mode")
    return SchemeSearchResponse(
        total=len(schemes),
        schemes=[_localize_summary(db, s, norm_lang, translator) for s in schemes],
        live_gov_results=live_hits,
        live_search_mode=live_mode,
    )


@router.get("/scheduler/status")
def scheduler_status():
    """Inspect daily background scheme verification scheduler status."""
    return get_scheduler_status()


@router.post("/ingest", response_model=SchemeIngestResponse, status_code=status.HTTP_201_CREATED)
def ingest_new_scheme(
    payload: SchemeIngestRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Parse a new government scheme from URL or text into rules, SQL, and ChromaDB."""
    ingestor = SchemeIngestor()
    try:
        result = ingestor.ingest(
            db=db,
            source_url=payload.source_url,
            raw_text=payload.raw_text,
            scheme_id=payload.scheme_id,
            category=payload.category,
            government_level=payload.government_level,
            state_name=payload.state_name,
            language=payload.language,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch or parse scheme source: {exc}",
        ) from exc
    return SchemeIngestResponse(**result)


@router.post("/ingest-pdf", response_model=SchemeIngestResponse, status_code=status.HTTP_201_CREATED)
async def ingest_new_scheme_pdf(
    file: UploadFile = File(...),
    source_url: str = Form(default="https://www.myscheme.gov.in"),
    scheme_id: Optional[str] = Form(default=None),
    category: Optional[str] = Form(default=None),
    government_level: Optional[str] = Form(default="Central"),
    state_name: Optional[str] = Form(default="All India"),
    language: str = Form(default="en"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload a scheme PDF, extract rules & metadata into SQL, and index chunks into ChromaDB."""
    saved_path = await save_validated_pdf(file)
    pages = extract_pdf_pages(saved_path)
    combined_text = "\n\n".join(text for _page, text in pages)
    if not combined_text.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not extract readable text from the uploaded PDF.",
        )
    ingestor = SchemeIngestor()
    result = ingestor.ingest(
        db=db,
        source_url=source_url,
        raw_text=combined_text,
        scheme_id=scheme_id,
        category=category,
        government_level=government_level,
        state_name=state_name,
        language=language,
    )
    return SchemeIngestResponse(**result)


@router.get("/catalog/stats", response_model=CatalogStatsResponse)
def catalog_stats(db: Session = Depends(get_db)):
    """Return live counts of indexed Central/State schemes, states covered, and ChromaDB chunks."""
    all_active = db.query(Scheme).filter(Scheme.status == "active").all()
    central_count = sum(1 for s in all_active if (s.government_level or "").lower() == "central")
    state_count = sum(1 for s in all_active if (s.government_level or "").lower() == "state")
    states = sorted({s.state_name for s in all_active if s.state_name})
    categories = sorted({s.category for s in all_active if s.category})
    kb_docs = db.query(SchemeDocument).count()
    chroma_chunks = get_vector_store().count()
    return CatalogStatsResponse(
        total_schemes=len(all_active),
        central_schemes=central_count,
        state_schemes=state_count,
        states_covered=states,
        categories=categories,
        total_kb_documents=kb_docs,
        chroma_chunks=chroma_chunks,
    )


@router.post("/bulk-import", response_model=BulkImportResponse, status_code=status.HTTP_201_CREATED)
async def bulk_import_schemes(
    file: UploadFile = File(...),
    default_category: Optional[str] = Form(default=None),
    default_state: Optional[str] = Form(default=None),
    language: str = Form(default="en"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload a CSV or JSON scheme dataset (data.gov.in / custom) and batch-index into SQL + ChromaDB."""
    filename = (file.filename or "").lower()
    if not (filename.endswith(".csv") or filename.endswith(".json")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .csv and .json dataset files are supported.",
        )
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dataset exceeds 10 MB size limit.",
        )
    crawler = SchemeCrawler()
    try:
        res = crawler.import_csv_or_json(
            db=db,
            file_bytes=content,
            filename=file.filename or "dataset.json",
            default_category=default_category,
            default_state=default_state,
            language=language,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return BulkImportResponse(**res)


@router.post("/crawler/sync", response_model=BulkImportResponse)
def crawler_sync_official_portals(
    payload: CrawlerSyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Trigger the official .gov.in / .nic.in portal & RSS batch crawler."""
    crawler = SchemeCrawler()
    res = crawler.sync_from_official_sources(
        db=db,
        urls=payload.urls,
        category_hint=payload.category_hint,
        state_hint=payload.state_hint,
        limit=max(1, min(payload.limit, 10)),
    )
    return BulkImportResponse(**res)


@router.post("/save-official", response_model=SchemeIngestResponse, status_code=status.HTTP_201_CREATED)
def save_discovered_official_scheme(
    payload: SchemeIngestRequest,
    db: Session = Depends(get_db),
):
    """One-click save for a live .gov.in / .nic.in discovered scheme so the catalog grows organically."""
    source_url = (payload.source_url or "").strip()
    if not source_url or not is_trusted_gov_domain(source_url):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="One-click save requires an official Indian government (.gov.in / .nic.in / .org.in) URL.",
        )
    ingestor = SchemeIngestor()
    try:
        result = ingestor.ingest(
            db=db,
            source_url=source_url,
            raw_text=payload.raw_text,
            scheme_id=payload.scheme_id,
            category=payload.category,
            government_level=payload.government_level,
            state_name=payload.state_name,
            language=payload.language,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to ingest official government source: {exc}",
        ) from exc
    return SchemeIngestResponse(**result)


@router.get("/search", response_model=SchemeSearchResponse)
def search_schemes(
    q: str = Query(min_length=1, description="Natural-language or scheme name query"),
    state: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    lang: str = Query(default="en"),
    db: Session = Depends(get_db),
):
    """Search schemes by natural language or scheme title."""
    schemes = list_and_search_schemes(db=db, q=q, state=state, category=category)
    norm_lang = normalize_lang(lang)
    translator = TranslationService()
    live_hits = []
    live_mode = None
    if q and q.strip() and not schemes:
        gov_res = GovSearchService().search_official_sources(q.strip(), max_results=4)
        live_hits = [LiveGovSearchHit(**h) for h in gov_res.get("results", [])]
        live_mode = gov_res.get("search_mode")
    return SchemeSearchResponse(
        total=len(schemes),
        schemes=[_localize_summary(db, s, norm_lang, translator) for s in schemes],
        live_gov_results=live_hits,
        live_search_mode=live_mode,
    )


@router.get("/{scheme_id}", response_model=SchemeDetailOut)
def get_scheme_detail(
    scheme_id: str,
    lang: str = Query(default="en"),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Retrieve complete verified details, rules, documents, and related schemes."""
    scheme = db.query(Scheme).filter(Scheme.id == scheme_id).first()
    if not scheme:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scheme '{scheme_id}' not found.",
        )

    if current_user:
        record_scheme_view(db, current_user.id, scheme.id)

    related = get_related_schemes(db, scheme, limit=3)
    detail = SchemeDetailOut.model_validate(scheme)
    norm_lang = normalize_lang(lang)
    translator = TranslationService()
    if norm_lang not in ("en", "hi"):
        loc = translator.get_localized_scheme(db, scheme, norm_lang)
        detail.name = loc["name"]
        detail.short_description = loc["short_description"]
        detail.description = loc["description"]
        detail.benefits = loc["benefits"]
        detail.eligibility_summary = loc["eligibility_summary"]
    detail.related_schemes = [_localize_summary(db, r, norm_lang, translator) for r in related]
    return detail
