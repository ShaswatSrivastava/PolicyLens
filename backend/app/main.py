"""PolicyLens FastAPI Application Entrypoint."""

import gc
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, chatbot, checklists, documents, eligibility, schemes
from app.core.config import get_settings
from app.database.connection import Base, SessionLocal, engine
from app.database.seed import seed_database
from app.services.rag_service import RAGService
from app.services.scheduler_service import shutdown_scheduler, start_scheduler

# Import models so metadata knows every table
import app.models  # noqa: F401

logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize schema (for local dev), seed verified schemes, and warm ChromaDB RAG."""
    try:
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            seed_database(db)
            rag = RAGService()
            newly_ingested = rag.ensure_seed_knowledge_base_ingested(db)
            logger.info("PolicyLens startup complete. Newly indexed KB docs: %d", newly_ingested)
            gc.collect()
        finally:
            db.close()
        start_scheduler()
    except Exception as exc:
        logger.error("Startup initialization encountered an issue: %s", exc)
    yield
    shutdown_scheduler()


app = FastAPI(
    title="PolicyLens API",
    description="AI-Powered Indian Government Scheme Discovery, RAG Knowledge Base, and Deterministic Eligibility Engine.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

api_prefix = settings.API_V1_PREFIX
app.include_router(auth.router, prefix=api_prefix)
app.include_router(schemes.router, prefix=api_prefix)
app.include_router(eligibility.router, prefix=api_prefix)
app.include_router(chatbot.router, prefix=api_prefix)
app.include_router(documents.router, prefix=api_prefix)
app.include_router(checklists.router, prefix=api_prefix)


@app.get("/", tags=["System"])
def root_status():
    """Friendly root endpoint pointing visitors to the PolicyLens web app and API docs."""
    return {
        "service": "PolicyLens API",
        "status": "ok",
        "frontend_url": "https://policy-lens-nine.vercel.app",
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health", tags=["System"])
def health_check():
    """Service health and integration status endpoint."""
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "database_dialect": engine.dialect.name,
        "gemini_configured": settings.gemini_configured,
        "gemini_model": settings.GEMINI_MODEL,
    }
