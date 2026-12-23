"""Tests for schemes discovery, eligibility endpoint, and checklist lifecycle."""


def _auth_headers(client):
    resp = client.post(
        "/api/auth/login",
        json={"email": "demo@policylens.in", "password": "DemoPass@123"},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_list_search_and_detail_schemes(client):
    resp = client.get("/api/schemes")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 7

    search_resp = client.get("/api/schemes/search", params={"q": "farmer kisan"})
    assert search_resp.status_code == 200
    ids = [s["id"] for s in search_resp.json()["schemes"]]
    assert "PM_KISAN" in ids

    detail_resp = client.get("/api/schemes/PM_KISAN")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["official_url"] == "https://pmkisan.gov.in"
    assert len(detail["required_documents"]) >= 3


def test_eligibility_check_endpoint_categories(client):
    payload = {
        "language": "en",
        "include_ai_explanation": False,
        "save_to_profile": False,
        "profile": {
            "age": 30,
            "annual_income": 150000,
            "occupation": "farmer",
            "land_ownership": True,
            "is_land_cultivable": True,
            "land_in_own_name": "yes",
            "land_cutoff_compliant": "before_feb_2019",
            "pmkisan_ekyc_status": "both_completed",
            "is_income_tax_payer": False,
            "is_govt_employee": False,
            "monthly_pension": 0,
            "has_bank_account": True,
            "urban_or_rural": "rural",
            "owns_pucca_house": False,
        },
    }
    resp = client.post("/api/eligibility/check", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    eligible_ids = {s["scheme_id"] for s in data["eligible"]}
    not_eligible_ids = {s["scheme_id"] for s in data["not_eligible"]}
    assert "PM_KISAN" in eligible_ids
    assert "ATAL_PENSION" in eligible_ids
    # Rural resident cannot qualify for PMAY-Urban
    assert "PMAY_U_2" in not_eligible_ids


def test_checklist_creation_and_progress_update(client):
    headers = _auth_headers(client)
    create_resp = client.post(
        "/api/checklists",
        json={"scheme_id": "PM_KISAN", "notes": "Preparing documents"},
        headers=headers,
    )
    assert create_resp.status_code == 201
    checklist = create_resp.json()
    assert checklist["scheme_id"] == "PM_KISAN"
    assert len(checklist["items"]) >= 3
    assert checklist["progress"] == 0.0

    # Mark first two documents complete
    updated_items = checklist["items"]
    updated_items[0]["completed"] = True
    updated_items[1]["completed"] = True
    patch_resp = client.patch(
        f"/api/checklists/{checklist['id']}",
        json={"items": updated_items},
        headers=headers,
    )
    assert patch_resp.status_code == 200
    patched = patch_resp.json()
    assert patched["progress"] > 0.0

    list_resp = client.get("/api/checklists", headers=headers)
    assert list_resp.status_code == 200
    assert any(c["id"] == checklist["id"] for c in list_resp.json())

    # Delete checklist CRUD verification
    del_resp = client.delete(f"/api/checklists/{checklist['id']}", headers=headers)
    assert del_resp.status_code == 204


def test_profile_crud_dashboard_history_and_upload_validation(client):
    headers = _auth_headers(client)

    # Update profile via PATCH /api/auth/me
    patch_me = client.patch(
        "/api/auth/me",
        json={
            "preferred_language": "en",
            "profile": {"district": "Varanasi", "age": 33},
        },
        headers=headers,
    )
    assert patch_me.status_code == 200
    assert patch_me.json()["profile"]["district"] == "Varanasi"

    # View scheme detail records recently viewed, then verify dashboard
    assert client.get("/api/schemes/PM_KISAN", headers=headers).status_code == 200
    dash = client.get("/api/auth/dashboard", headers=headers)
    assert dash.status_code == 200
    assert any(rv["id"] == "PM_KISAN" for rv in dash.json()["recently_viewed"])

    # Run authenticated eligibility check & verify history
    elig = client.post(
        "/api/eligibility/check",
        json={"language": "en", "include_ai_explanation": False, "profile": {"age": 33}},
        headers=headers,
    )
    assert elig.status_code == 200
    hist = client.get("/api/eligibility/history", headers=headers)
    assert hist.status_code == 200
    assert len(hist.json()) >= 1

    # Scheme documents endpoint
    docs_resp = client.get("/api/schemes/PM_KISAN/documents")
    assert docs_resp.status_code == 200
    assert len(docs_resp.json()) >= 3

    # Upload validation: reject non-PDF and fake PDF signature
    bad_ext = client.post(
        "/api/documents/upload",
        data={"document_name": "Bad", "source_url": "https://pmkisan.gov.in"},
        files={"file": ("notes.txt", b"hello", "text/plain")},
        headers=headers,
    )
    assert bad_ext.status_code == 400

    bad_magic = client.post(
        "/api/documents/upload",
        data={"document_name": "Fake PDF", "source_url": "https://pmkisan.gov.in"},
        files={"file": ("fake.pdf", b"NOT_A_PDF_HEADER", "application/pdf")},
        headers=headers,
    )
    assert bad_magic.status_code == 400
