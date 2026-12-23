"""5-Case PolicyLens Evaluation Benchmark (T1-T5) & Multi-Turn Follow-Up Verification.

Measures:
- Eligibility classification accuracy
- Missing-information detection
- Irrelevant recommendation rate
- Citation correctness (strict scheme-to-source binding)
- Hallucination / AI availability honesty rate
- Location-based filtering accuracy
"""


def test_five_case_evaluation_dataset_and_metrics(client):
    results_summary = []

    # T1: Rural MP, 1.5L income, 2 acres -> Investigate PM-KISAN, Verify PM-JAY, Conditional PMAY-G; filter SSY & Scholarships & PMAY-U
    t1 = client.post(
        "/api/chat",
        json={
            "message": "My annual income is ₹1.5 lakh. I live in rural Madhya Pradesh, own 2 acres of land, and want financial assistance."
        },
    )
    assert t1.status_code == 200
    d1 = t1.json()
    d1_cards = {c["id"]: c for c in d1["scheme_cards"]}
    d1_elig = {r["scheme_id"]: r for r in d1["eligibility_results"]}
    t1_pass = (
        d1_elig["PM_KISAN"]["status"] == "POTENTIALLY_ELIGIBLE"
        and d1_elig["PM_JAY"]["status"] == "NEEDS_VERIFICATION"
        and "PMAY_GRAMIN" in d1_elig
        and "PM_USP_CSSS" not in d1_elig
        and "SUKANYA_SAMRIDDHI" not in d1_elig
        and "PMAY_U_2" not in d1_elig
        and len(d1["followup_questions"]) >= 4
        and d1["gemini_configured"] is False
    )
    assert t1_pass, f"T1 failed: cards={list(d1_cards)}, elig_pmkisan={d1_elig.get('PM_KISAN')}"
    results_summary.append(("T1", t1_pass, d1))

    # T2: Urban Delhi, 1.5L income -> Exclude rural-only scheme recommendations
    t2 = client.post(
        "/api/chat",
        json={
            "message": "My annual income is 1.5 lakh and I live in urban Delhi. Which government schemes can I apply for?"
        },
    )
    assert t2.status_code == 200
    d2 = t2.json()
    d2_elig_ids = set(r["scheme_id"] for r in d2["eligibility_results"])
    t2_pass = (
        "PMAY_GRAMIN" not in d2_elig_ids
        and "MGNREGA" not in d2_elig_ids
        and "DDU_GKY" not in d2_elig_ids
        and "MP_LADLI_BEHNA" not in d2_elig_ids
    )
    assert t2_pass, f"T2 leaked rural/other-state scheme: {d2_elig_ids}"
    results_summary.append(("T2", t2_pass, d2))

    # T3: Rural MP, no agricultural land -> Do NOT recommend PM-KISAN as eligible
    t3 = client.post(
        "/api/chat",
        json={
            "message": "I live in rural Madhya Pradesh with annual income 1.5 lakh and I own no agricultural land."
        },
    )
    assert t3.status_code == 200
    d3 = t3.json()
    d3_cards = {c["id"] for c in d3["scheme_cards"]}
    d3_elig = {r["scheme_id"]: r for r in d3["eligibility_results"]}
    t3_pass = (
        d3_elig["PM_KISAN"]["status"] == "NOT_ELIGIBLE"
        and "PM_KISAN" not in d3_cards
    )
    assert t3_pass, f"T3 wrongly recommended PM-KISAN: cards={d3_cards}, status={d3_elig.get('PM_KISAN')}"
    results_summary.append(("T3", t3_pass, d3))

    # T4: Rural MP, no permanent house -> Investigate PMAY-G (Conditional)
    t4 = client.post(
        "/api/chat",
        json={
            "message": "I live in rural Madhya Pradesh, have no permanent house, and earn 1.2 lakh per year."
        },
    )
    assert t4.status_code == 200
    d4 = t4.json()
    d4_elig = {r["scheme_id"]: r for r in d4["eligibility_results"]}
    t4_pass = (
        "PMAY_GRAMIN" in d4_elig
        and d4_elig["PMAY_GRAMIN"]["status"] == "POTENTIALLY_ELIGIBLE"
        and "PMAY_U_2" not in d4_elig
        and any(q["scheme_id"] == "PMAY_GRAMIN" for q in d4["followup_questions"])
    )
    assert t4_pass, f"T4 failed PMAY-G check: {d4_elig.get('PMAY_GRAMIN')}"
    results_summary.append(("T4", t4_pass, d4))

    # T5: Parent of a girl child under 10 with savings intent -> Consider SSY
    t5 = client.post(
        "/api/chat",
        json={
            "message": "I am a parent of a 6-year-old girl child and want a safe long-term savings scheme for her future."
        },
    )
    assert t5.status_code == 200
    d5 = t5.json()
    d5_elig = {r["scheme_id"]: r for r in d5["eligibility_results"]}
    t5_pass = (
        "SUKANYA_SAMRIDDHI" in d5_elig
        and d5_elig["SUKANYA_SAMRIDDHI"]["status"] == "ELIGIBLE"
    )
    assert t5_pass, f"T5 failed SSY inclusion: {d5_elig.get('SUKANYA_SAMRIDDHI')}"
    results_summary.append(("T5", t5_pass, d5))

    # Compute 6 Quantitative Evaluation Metrics across T1-T5
    classification_accuracy = sum(1 for _, ok, _ in results_summary if ok) / len(results_summary)
    assert classification_accuracy == 1.0

    # Strict scheme-to-citation binding check: every citation must match an actual shown/evaluated scheme
    citation_checks = []
    for _, _, resp in results_summary:
        shown_ids = {c["id"] for c in resp["scheme_cards"]} | {r["scheme_id"] for r in resp["eligibility_results"]}
        for cit in resp["citations"]:
            citation_checks.append(cit.get("scheme_id") in shown_ids)
    citation_correctness = (sum(1 for ok in citation_checks if ok) / len(citation_checks)) if citation_checks else 1.0
    assert citation_correctness == 1.0

    # Hallucination check: when GEMINI_API_KEY is unset, ai_mode never claims gemini_rag
    assert all(resp["ai_mode"] != "gemini_rag" and resp["gemini_configured"] is False for _, _, resp in results_summary)


def test_multiturn_followup_answers_resolve_pmkisan_cleanly(client):
    turn1 = client.post(
        "/api/chat",
        json={
            "message": "My annual income is ₹1.5 lakh. I live in rural Madhya Pradesh, own 2 acres of land, and want financial assistance."
        },
    )
    assert turn1.status_code == 200
    conv_id = turn1.json()["conversation_id"]
    assert any(q["field"] == "land_in_own_name" for q in turn1.json()["followup_questions"])

    # User submits answers to the interactive follow-up questions with eKYC completed
    turn2 = client.post(
        "/api/chat",
        json={
            "conversation_id": conv_id,
            "message": "Submitted follow-up eligibility details.",
            "profile_override": {
                "land_in_own_name": "yes",
                "land_cutoff_compliant": "before_feb_2019",
                "family_exclusion_applies": False,
                "is_land_cultivable": True,
                "pmkisan_ekyc_status": "both_completed",
            },
        },
    )
    assert turn2.status_code == 200
    d2 = turn2.json()
    d2_elig = {r["scheme_id"]: r for r in d2["eligibility_results"]}
    assert d2_elig["PM_KISAN"]["status"] == "ELIGIBLE"
    assert d2_elig["PM_JAY"]["status"] == "NEEDS_VERIFICATION"


def test_rahul_profile_fixes_aif_ddugky_pmkisan_pmayg_and_evidence(client):
    """Regression suite covering Problems 1-5 and RAG evidence binding."""
    resp = client.post(
        "/api/chat",
        json={
            "message": (
                "My name is Rahul, I am 28 years old from a farmer's family in rural Madhya Pradesh, "
                "annual income ₹1.5 lakh, and we own 2 acres of land in my father's name. "
                "I want financial assistance for agriculture, housing, healthcare and overall financial security."
            )
        },
    )
    assert resp.status_code == 200
    data = resp.json()

    elig_by_id = {r["scheme_id"]: r for r in data["eligibility_results"]}
    cards_by_id = {c["id"]: c for c in data["scheme_cards"]}

    # Problem 1: AIF must NOT be ELIGIBLE when project/entity/investment are unknown
    if "AGRI_INFRA_FUND" in elig_by_id:
        assert elig_by_id["AGRI_INFRA_FUND"]["status"] in {"POTENTIALLY_ELIGIBLE", "NEEDS_VERIFICATION"}
        assert elig_by_id["AGRI_INFRA_FUND"]["status"] != "ELIGIBLE"
        assert any(q["scheme_id"] == "AGRI_INFRA_FUND" for q in data["followup_questions"])

    # Problem 2: DDU-GKY must NOT appear in primary results or as ELIGIBLE when no skill/employment requested
    assert "DDU_GKY" not in elig_by_id
    assert "DDU_GKY" not in cards_by_id
    assert data.get("other_opportunities", []) == []

    # Problem 3: PM-KISAN missing_count == len(missing_information) & father_or_family distinguished
    assert "PM_KISAN" in elig_by_id
    pm_kisan_res = elig_by_id["PM_KISAN"]
    assert pm_kisan_res["status"] == "POTENTIALLY_ELIGIBLE"
    assert pm_kisan_res["missing_count"] == len(pm_kisan_res["missing_information"])
    assert str(pm_kisan_res["missing_count"]) in data["reply"]

    # Every evaluated result must satisfy missing_count == len(missing_information)
    for item in data["eligibility_results"]:
        assert item["missing_count"] == len(item["missing_information"])

    # Problem 4: PMAY-G is included without rejecting on 2 acres, and asks housing/Awaas+ follow-ups
    assert "PMAY_GRAMIN" in elig_by_id
    assert elig_by_id["PMAY_GRAMIN"]["status"] != "NOT_ELIGIBLE"
    assert any(q["scheme_id"] == "PMAY_GRAMIN" for q in data["followup_questions"])

    # Problem 5: Intent categorization separates Agriculture, Housing, Healthcare
    cats = data.get("categorized_recommendations", {})
    assert "Agriculture" in cats
    assert "Housing" in cats
    assert "Healthcare" in cats
    assert "DDU-GKY" not in data["reply"] or "Other relevant opportunities" not in data["reply"]

    # RAG evidence requirement: condition_evidence exists cleanly without Application Procedure instructions
    for card in data["scheme_cards"]:
        for ce in card.get("condition_evidence", []):
            assert ce["document_name"]
            assert ce["quoted_passage"]
            assert "application procedure:" not in ce["quoted_passage"].lower()
            assert "[application_instructions]" not in ce["quoted_passage"].lower()

    # Skill/employment follow-up prompt SHOULD surface DDU-GKY under other_opportunities (never primary cash)
    skill_resp = client.post(
        "/api/chat",
        json={
            "message": (
                "I am 24 years old in rural Madhya Pradesh looking for skill training, job placement, and agricultural assistance."
            )
        },
    )
    assert skill_resp.status_code == 200
    skill_data = skill_resp.json()
    opp_ids = {o["scheme_id"] for o in skill_data.get("other_opportunities", [])}
    assert "DDU_GKY" in opp_ids
    assert "DDU_GKY" not in {c["id"] for c in skill_data["scheme_cards"]}


def test_hyphenated_age_pmkusum_rules_deduped_evidence_and_gemini_fallback_error(client):
    """Verify hyphenated age ('28-year-old'), PM-KUSUM gating, deduped PM-JAY evidence, and honest Gemini error messaging."""
    resp = client.post(
        "/api/chat",
        json={
            "message": (
                "I am a 28-year-old farmer in rural Madhya Pradesh with annual income ₹1.5 lakh and 2 acres of land. "
                "Which agricultural and health schemes apply?"
            )
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    elig_by_id = {r["scheme_id"]: r for r in data["eligibility_results"]}

    # 1. Age 28 extracted cleanly from '28-year-old' -> KCC and AIF must NOT ask for 'Provide age'
    import re
    for sid in ("KCC_AGRICULTURE", "AGRI_INFRA_FUND"):
        if sid in elig_by_id:
            missing_joined = " | ".join(elig_by_id[sid]["missing_information"]).lower()
            assert "provide age" not in missing_joined
            assert not re.search(r"\bage\b", missing_joined)
            passed_joined = " | ".join(elig_by_id[sid]["conditions_passed"]).lower()
            assert "18" in passed_joined and "year" in passed_joined

    # 2. PM-KUSUM must NOT be marked ELIGIBLE purely from farmer + land
    if "PM_KUSUM" in elig_by_id:
        assert elig_by_id["PM_KUSUM"]["status"] == "POTENTIALLY_ELIGIBLE"
        assert elig_by_id["PM_KUSUM"]["missing_count"] >= 2

    # 3. No scheme card or eligibility result should have duplicate quoted_passage in condition_evidence
    for card in data["scheme_cards"]:
        quotes = [ce["quoted_passage"].strip() for ce in card.get("condition_evidence", [])]
        assert len(quotes) == len(set(quotes)), f"Duplicate evidence on {card['id']}: {quotes}"

    # 4. When gemini_configured=True fails at runtime, fallback reply must NOT say 'GEMINI_API_KEY is not configured'
    from app.services.gemini_service import GeminiService

    fallback = GeminiService._build_deterministic_fallback_reply(
        language="en",
        eligibility_results=data["eligibility_results"],
        scheme_summaries=[],
        retrieved_docs=[],
        gemini_configured=True,
        gemini_error="429 ResourceExhausted",
    )
    assert "is not configured" not in fallback
    assert "Gemini API call failed (429 ResourceExhausted)" in fallback

    candidates = GeminiService()._candidate_models()
    assert "gemini-3.5-flash-lite" in candidates
    assert "gemini-1.5-flash" not in candidates

    # 5. Gemini 3 multi-block list responses must unwrap to clean Markdown without 'signature' JSON
    raw_blocks = [
        {"type": "thinking", "thinking": "Internal reasoning"},
        {"type": "text", "text": "Hello! Here is your grounded scheme summary.", "extras": {"signature": "abc123"}},
    ]
    extracted = GeminiService._extract_text_content(raw_blocks)
    assert extracted == "Hello! Here is your grounded scheme summary."
    assert "signature" not in extracted
