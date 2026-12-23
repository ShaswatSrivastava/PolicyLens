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
