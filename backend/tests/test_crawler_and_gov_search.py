"""Tests for 50+ scheme catalog expansion, state filtering, bulk CSV/JSON crawler, and .gov.in fallback."""

import io
import json
from unittest.mock import patch


def _login_headers(client):
    resp = client.post(
        "/api/auth/login",
        json={"email": "demo@policylens.in", "password": "DemoPass@123"},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_expanded_catalog_and_state_filtering(client):
    stats_resp = client.get("/api/schemes/catalog/stats")
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["total_schemes"] >= 55
    assert stats["central_schemes"] >= 25
    assert stats["state_schemes"] >= 15
    assert "Madhya Pradesh" in stats["states_covered"]
    assert "Maharashtra" in stats["states_covered"]
    assert "MSME & Startups" in stats["categories"]
    assert "Skills & Employment" in stats["categories"]

    # State filtering returns All India + selected state schemes
    mp_resp = client.get("/api/schemes", params={"state": "Madhya Pradesh", "government_level": "State"})
    assert mp_resp.status_code == 200
    mp_ids = [s["id"] for s in mp_resp.json()["schemes"]]
    assert "MP_LADLI_BEHNA" in mp_ids
    assert "MH_MAJHI_LADKI_BAHIN" not in mp_ids


def test_state_eligibility_missing_and_mismatch(client):
    # Eligible Madhya Pradesh woman for MP_LADLI_BEHNA
    ok_resp = client.post(
        "/api/eligibility/check",
        json={
            "scheme_ids": ["MP_LADLI_BEHNA"],
            "language": "en",
            "include_ai_explanation": False,
            "save_to_profile": False,
            "profile": {
                "state": "Madhya Pradesh",
                "gender": "female",
                "age": 30,
                "annual_income": 180000,
                "is_income_tax_payer": False,
                "is_govt_employee": False,
            },
        },
    )
    assert ok_resp.status_code == 200
    assert len(ok_resp.json()["eligible"]) == 1

    # Different state resident -> NOT_ELIGIBLE with clear state explanation
    mismatch_resp = client.post(
        "/api/eligibility/check",
        json={
            "scheme_ids": ["MP_LADLI_BEHNA"],
            "language": "en",
            "include_ai_explanation": False,
            "save_to_profile": False,
            "profile": {
                "state": "Maharashtra",
                "gender": "female",
                "age": 30,
                "annual_income": 180000,
                "is_income_tax_payer": False,
                "is_govt_employee": False,
            },
        },
    )
    assert mismatch_resp.status_code == 200
    assert len(mismatch_resp.json()["not_eligible"]) == 1

    # Missing state -> POTENTIALLY_ELIGIBLE (never automatic failure)
    missing_resp = client.post(
        "/api/eligibility/check",
        json={
            "scheme_ids": ["MP_LADLI_BEHNA"],
            "language": "en",
            "include_ai_explanation": False,
            "save_to_profile": False,
            "profile": {
                "gender": "female",
                "age": 30,
                "annual_income": 180000,
                "is_income_tax_payer": False,
                "is_govt_employee": False,
            },
        },
    )
    assert missing_resp.status_code == 200
    assert len(missing_resp.json()["potentially_eligible"]) == 1


def test_bulk_csv_and_json_import_into_sql_and_chroma(client):
    headers = _login_headers(client)
    csv_payload = (
        "scheme_id,scheme_name,department,state_name,category,official_url,benefits,eligibility_summary\n"
        "CSV_TEST_YOUTH_GRANT,Youth Innovation Micro Grant,Ministry of Youth Affairs,All India,Skills & Employment,"
        "https://yas.gov.in,Rs 50000 innovation micro grant,Indian youth aged 18 to 30 with annual income not exceeding 3 lakh\n"
    )
    csv_resp = client.post(
        "/api/schemes/bulk-import",
        files={"file": ("schemes.csv", io.BytesIO(csv_payload.encode("utf-8")), "text/csv")},
        headers=headers,
    )
    assert csv_resp.status_code == 201, csv_resp.text
    csv_data = csv_resp.json()
    assert csv_data["imported_count"] == 1
    assert csv_data["total_chunks_indexed"] >= 1
    assert csv_data["items"][0]["scheme_id"] == "CSV_TEST_YOUTH_GRANT"

    # Immediately queryable via Eligibility Engine
    elig_resp = client.post(
        "/api/eligibility/check",
        json={
            "scheme_ids": ["CSV_TEST_YOUTH_GRANT"],
            "language": "en",
            "include_ai_explanation": False,
            "save_to_profile": False,
            "profile": {"age": 24, "annual_income": 200000},
        },
    )
    assert elig_resp.status_code == 200
    data = elig_resp.json()
    assert len(data["eligible"]) + len(data["potentially_eligible"]) == 1

    # Also test JSON dataset upload
    json_payload = json.dumps(
        {
            "schemes": [
                {
                    "id": "JSON_STATE_CRAFT",
                    "name": "Rajasthan Handicraft Artisan Support",
                    "state_name": "Rajasthan",
                    "category": "MSME & Startups",
                    "official_url": "https://industries.rajasthan.gov.in",
                    "benefits": "Interest subsidy on artisan workshop loans",
                    "eligibility": "Traditional artisans aged 18+ residing in Rajasthan",
                }
            ]
        }
    )
    json_resp = client.post(
        "/api/schemes/bulk-import",
        files={"file": ("data_gov.json", io.BytesIO(json_payload.encode("utf-8")), "application/json")},
        headers=headers,
    )
    assert json_resp.status_code == 201
    assert json_resp.json()["imported_count"] == 1


def test_crawler_sync_domain_validation_and_mock_gov_fetch(client):
    headers = _login_headers(client)

    class _FakeResp:
        status_code = 200
        headers = {"content-type": "text/html"}
        text = (
            "<html><body><h1>PM E-DRIVE Electric Mobility Subsidy</h1>"
            "<p>Central demand incentive for electric two wheelers and e-rickshaws across India. "
            "Applicant minimum age 18 years with valid Aadhaar Card and Bank Account Passbook. "
            "Annual income under 5 lakh rupees for commercial e-rickshaw beneficiaries.</p></body></html>"
        )

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url):
            return _FakeResp()

    with patch("app.services.scheme_crawler.httpx.Client", _FakeClient):
        sync_resp = client.post(
            "/api/schemes/crawler/sync",
            json={
                "urls": [
                    "https://example-untrusted.com/fake",
                    "https://pmedrive.heavyindustries.gov.in/guidelines",
                ],
                "category_hint": "MSME & Startups",
                "limit": 5,
            },
            headers=headers,
        )
    assert sync_resp.status_code == 200, sync_resp.text
    res = sync_resp.json()
    assert res["failed_count"] == 1  # Non-.gov.in rejected
    assert res["imported_count"] == 1  # .gov.in ingested


def test_live_gov_fallback_search_chat_and_one_click_save(client):
    # Query for a fictional/unlisted scheme to trigger .gov.in fallback without network dependency
    fake_gov_res = {
        "results": [
            {
                "title": "Namo Drone Didi Women SHG Scheme",
                "official_url": "https://agricoop.gov.in/namo-drone-didi",
                "domain": "agricoop.gov.in",
                "snippet": "Provides 80% financial assistance up to Rs 8 lakh to Women SHGs for agricultural drones.",
                "raw_text_for_ingest": (
                    "Namo Drone Didi Scheme\n"
                    "Department: Ministry of Agriculture & Farmers Welfare\n"
                    "Provides 80% subsidy up to Rs 8 lakh for Women SHGs. Applicant minimum age 18 years. "
                    "Required documents include Aadhaar Card and Bank Account Passbook."
                ),
                "verified_domain": True,
            }
        ],
        "search_mode": "india_gov_live_search",
        "summary_text": "",
        "note": "",
    }

    with patch(
        "app.services.gov_search_service.GovSearchService.search_official_sources",
        return_value=fake_gov_res,
    ):
        search_resp = client.get("/api/schemes/search", params={"q": "Namo Drone Didi"})
        assert search_resp.status_code == 200
        s_data = search_resp.json()
        assert s_data["total"] == 0
        assert len(s_data["live_gov_results"]) == 1
        assert s_data["live_gov_results"][0]["domain"] == "agricoop.gov.in"

        chat_resp = client.post(
            "/api/chat",
            json={"message": "Tell me about Namo Drone Didi", "language": "en"},
        )
        assert chat_resp.status_code == 200, chat_resp.text
        c_data = chat_resp.json()
        assert len(c_data["live_gov_results"]) == 1
        assert "agricoop.gov.in" in c_data["reply"]

    # One-click save to PolicyLens database works strictly for .gov.in URLs
    save_resp = client.post(
        "/api/schemes/save-official",
        json={
            "source_url": "https://agricoop.gov.in/namo-drone-didi",
            "raw_text": fake_gov_res["results"][0]["raw_text_for_ingest"],
            "category": "Agriculture",
            "government_level": "Central",
            "state_name": "All India",
        },
    )
    assert save_resp.status_code == 201, save_resp.text
    assert save_resp.json()["chunks_indexed"] >= 1
