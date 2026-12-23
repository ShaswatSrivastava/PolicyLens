"""Tests for ChromaDB RAG ingestion/retrieval, deduplication, and LangGraph chat workflow."""

from app.services.rag_service import RAGService


def test_rag_ingestion_deduplication_and_retrieval(db_session):
    rag = RAGService()
    rag.ensure_seed_knowledge_base_ingested(db_session)
    assert rag.vector_store.count() >= 7

    # Calling again must skip duplicates cleanly
    second_run = rag.ensure_seed_knowledge_base_ingested(db_session)
    assert second_run == 0

    # Retrieve PM-KISAN chunks
    chunks = rag.retrieve("PM KISAN 6000 income support farmer land", k=3)
    assert len(chunks) >= 1
    assert any(c["metadata"].get("scheme_id") == "PM_KISAN" for c in chunks)

    # Custom text deduplication test
    res1 = rag.ingest_text(
        db=db_session,
        content="Verified addendum for PM SVANidhi street vendor working capital loan tranche details.",
        document_name="PM SVANidhi Circular Test",
        source_url="https://pmsvanidhi.mohua.gov.in",
        scheme_id="PM_SVANIDHI",
        language="en",
    )
    assert res1["status"] == "ingested"

    res2 = rag.ingest_text(
        db=db_session,
        content="Verified addendum for PM SVANidhi street vendor working capital loan tranche details.",
        document_name="PM SVANidhi Circular Test",
        source_url="https://pmsvanidhi.mohua.gov.in",
        scheme_id="PM_SVANIDHI",
        language="en",
    )
    assert res2["status"] == "duplicate_skipped"


def test_langgraph_chat_english_and_hinglish(client, db_session):
    RAGService().ensure_seed_knowledge_base_ingested(db_session)

    # Hinglish / Hindi eligibility query
    resp_hi = client.post(
        "/api/chat",
        json={"message": "Meri annual income 2 lakh hai, main kaun si schemes ke liye eligible hoon?"},
    )
    assert resp_hi.status_code == 200, resp_hi.text
    data_hi = resp_hi.json()
    assert data_hi["language"] == "hi"
    assert data_hi["intent"] == "eligibility_check"
    assert len(data_hi["eligibility_results"]) >= 1
    assert len(data_hi["citations"]) >= 1
    assert data_hi["reply"]

    # English document inquiry
    resp_en = client.post(
        "/api/chat",
        json={"message": "What documents are required for PMAY?"},
    )
    assert resp_en.status_code == 200
    data_en = resp_en.json()
    assert data_en["language"] == "en"
    assert data_en["intent"] == "document_inquiry"
    assert any(card["id"] == "PMAY_U_2" for card in data_en["scheme_cards"])

    # Streaming SSE endpoint
    stream_resp = client.post(
        "/api/chat/stream",
        json={"message": "Tell me about PM-KISAN"},
    )
    assert stream_resp.status_code == 200
    assert "data:" in stream_resp.text
    assert '"type": "done"' in stream_resp.text


def test_gemini_error_handling_graceful_fallback():
    from unittest.mock import MagicMock
    from app.services.gemini_service import GeminiService

    svc = GeminiService()
    failing_llm = MagicMock()
    failing_llm.invoke.side_effect = RuntimeError("Simulated 429 Quota Exceeded")
    svc._get_llm = lambda: failing_llm

    reply, mode = svc.generate_grounded_answer(
        query="PM KISAN benefits?",
        language="en",
        intent="scheme_discovery",
        retrieved_docs=[],
        scheme_summaries=[
            {
                "id": "PM_KISAN",
                "name": "PM-KISAN",
                "name_hi": "पीएम-किसान",
                "category": "Agriculture",
                "benefits": "₹6,000 per year",
                "benefits_hi": "₹6,000 प्रति वर्ष",
                "eligibility_summary": "Landholding farmer families",
                "eligibility_summary_hi": "भूमिधारक किसान परिवार",
                "official_url": "https://pmkisan.gov.in",
            }
        ],
        eligibility_results=[],
    )
    assert mode == "deterministic_rag_fallback"
    assert "PM-KISAN" in reply

    expl = svc.explain_eligibility(
        {
            "scheme_name": "PM-KISAN",
            "status": "ELIGIBLE",
            "conditions_passed": ["Land ownership"],
            "conditions_failed": [],
            "missing_information": [],
            "official_url": "https://pmkisan.gov.in",
        },
        language="en",
    )
    assert expl is None


def test_chat_history_isolation_for_unauthenticated_users(client):
    login = client.post(
        "/api/auth/login",
        json={"email": "demo@policylens.in", "password": "DemoPass@123"},
    )
    token = login.json()["access_token"]
    chat = client.post(
        "/api/chat",
        json={"message": "What is PM SVANidhi?"},
        headers={"Authorization": f"Bearer {token}"},
    )
    conv_id = chat.json()["conversation_id"]

    # Unauthenticated request must NOT retrieve authenticated user's conversation
    anon_hist = client.get("/api/chat/history", params={"conversation_id": conv_id})
    assert anon_hist.status_code == 200
    assert anon_hist.json()["messages"] == []

    # Authenticated owner CAN retrieve it
    auth_hist = client.get(
        "/api/chat/history",
        params={"conversation_id": conv_id},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert auth_hist.status_code == 200
    assert len(auth_hist.json()["messages"]) == 2


def test_state_and_land_extraction_produces_ranked_state_aware_results(client):
    mp_resp = client.post(
        "/api/chat",
        json={
            "message": "My annual income is ₹1.5 lakh. I live in rural Madhya Pradesh, own 2 acres of land, and want financial assistance. Which government schemes can I apply for?"
        },
    )
    assert mp_resp.status_code == 200
    mp_data = mp_resp.json()
    mp_card_ids = [c["id"] for c in mp_data["scheme_cards"]]
    assert "PMAY_U_2" not in mp_card_ids  # Rural applicant should not see NOT_ELIGIBLE urban scheme
    assert "PM_USP_CSSS" not in mp_card_ids  # No academic intent -> Scholarship filtered out
    assert "SUKANYA_SAMRIDDHI" not in mp_card_ids  # No girl child -> SSY filtered out
    assert "PM_KISAN" in mp_card_ids
    assert "PM_JAY" in mp_card_ids
    assert len(mp_data["followup_questions"]) >= 4  # Asks PM-KISAN clarification questions
    mp_elig_ids = {r["scheme_id"] for r in mp_data["eligibility_results"]}
    assert "MP_LADLI_BEHNA" in mp_elig_ids
    assert "DL_LADLI_SCHEME" not in mp_elig_ids

    dl_resp = client.post(
        "/api/chat",
        json={
            "message": "My annual income is ₹1.5 lakh. I live in rural Delhi, own 2 acres of land, and want financial assistance. Which government schemes can I apply for?"
        },
    )
    assert dl_resp.status_code == 200
    dl_elig_ids = {r["scheme_id"] for r in dl_resp.json()["eligibility_results"]}
    assert "DL_LADLI_SCHEME" not in dl_elig_ids  # Correctly filtered out (no girl-child/student intent)
    assert "MP_LADLI_BEHNA" not in dl_elig_ids  # Location filter excludes Madhya Pradesh scheme
    assert "PM_KISAN" in dl_elig_ids

