"""Tests for Dynamic Scheme Ingestion (POST /api/schemes/ingest), APScheduler, and All-India Multilingual Caching."""

from app.models.scheme import SchemeTranslation
from app.services.rag_service import RAGService


def _login_headers(client):
    resp = client.post(
        "/api/auth/login",
        json={"email": "demo@policylens.in", "password": "DemoPass@123"},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_dynamic_scheme_ingestion_immediate_eligibility_and_rag(client, db_session):
    headers = _login_headers(client)
    guideline_text = (
        "PM Solar Rooftop Subsidy Demo Scheme\n"
        "Provides rooftop solar installation assistance for residential households. "
        "Annual household income must not exceed 6 lakh rupees. "
        "Applicant minimum age 18 years. Income tax payer applicants are not eligible under this demo rule. "
        "Required documents include Aadhaar Card, Income Certificate, and Bank Account Passbook."
    )

    ingest_resp = client.post(
        "/api/schemes/ingest",
        json={
            "scheme_id": "PM_SOLAR_DEMO",
            "source_url": "https://pmsuryaghar.gov.in",
            "raw_text": guideline_text,
            "category": "Housing",
            "government_level": "Central",
            "language": "en",
        },
        headers=headers,
    )
    assert ingest_resp.status_code == 201, ingest_resp.text
    ingested = ingest_resp.json()
    assert ingested["scheme_id"] == "PM_SOLAR_DEMO"
    assert ingested["rules_count"] >= 2
    assert ingested["documents_count"] >= 3
    assert ingested["chunks_indexed"] >= 1

    # Eligibility engine uses the ingested scheme immediately
    elig_resp = client.post(
        "/api/eligibility/check",
        json={
            "scheme_ids": ["PM_SOLAR_DEMO"],
            "language": "en",
            "include_ai_explanation": False,
            "save_to_profile": False,
            "profile": {
                "age": 30,
                "annual_income": 400000,
                "is_income_tax_payer": False,
            },
        },
    )
    assert elig_resp.status_code == 200
    data = elig_resp.json()
    assert any(s["scheme_id"] == "PM_SOLAR_DEMO" for s in data["eligible"])

    # Exclusion check: income tax payer -> NOT_ELIGIBLE
    elig_ex = client.post(
        "/api/eligibility/check",
        json={
            "scheme_ids": ["PM_SOLAR_DEMO"],
            "language": "en",
            "include_ai_explanation": False,
            "save_to_profile": False,
            "profile": {
                "age": 30,
                "annual_income": 400000,
                "is_income_tax_payer": True,
            },
        },
    )
    assert elig_ex.status_code == 200
    assert any(s["scheme_id"] == "PM_SOLAR_DEMO" for s in elig_ex.json()["not_eligible"])

    # ChromaDB RAG retrieves chunks from newly ingested scheme
    chunks = RAGService().retrieve("rooftop solar installation 6 lakh", k=3, scheme_id="PM_SOLAR_DEMO")
    assert len(chunks) >= 1


def test_scheduler_status_endpoint(client):
    resp = client.get("/api/schemes/scheduler/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["job_id"] == "daily_scheme_verification_check"
    assert "scheduler_running" in body


def test_multilingual_scheme_cache_eligibility_and_chat(client, db_session):
    # Request schemes in Tamil -> populates SQLite SchemeTranslation cache
    sch_ta = client.get("/api/schemes", params={"lang": "ta"})
    assert sch_ta.status_code == 200
    assert sch_ta.json()["total"] >= 7
    assert len(sch_ta.json()["schemes"][0]["required_documents"]) >= 1

    cached_rows = (
        db_session.query(SchemeTranslation)
        .filter(SchemeTranslation.language_code == "ta")
        .all()
    )
    assert len(cached_rows) >= 7

    # Eligibility check in Bengali returns Bengali disclaimer
    elig_bn = client.post(
        "/api/eligibility/check",
        json={
            "language": "bn",
            "include_ai_explanation": False,
            "save_to_profile": False,
            "profile": {"age": 72},
        },
    )
    assert elig_bn.status_code == 200
    elig_items = elig_bn.json()["eligible"]
    assert any(s["scheme_id"] == "PM_JAY" for s in elig_items)
    assert "প্রাথমিক" in elig_items[0]["disclaimer"]

    # Chat in Telugu returns Telugu language code & Telugu preamble
    chat_te = client.post(
        "/api/chat",
        json={"message": "Which schemes are for farmers?", "language": "te"},
    )
    assert chat_te.status_code == 200
    chat_data = chat_te.json()
    assert chat_data["language"] == "te"
    assert "ధృవీకరించబడిన" in chat_data["reply"]
