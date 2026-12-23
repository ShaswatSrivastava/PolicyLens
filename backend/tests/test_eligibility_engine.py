"""Unit tests for the deterministic rule-based EligibilityEngine (independent of Gemini)."""

from app.database.seed import SCHEMES_SEED
from app.services.eligibility_engine import EligibilityEngine

RULES_BY_ID = {item["id"]: item for item in SCHEMES_SEED}
engine = EligibilityEngine()


def test_pm_kisan_eligible_farmer():
    scheme = RULES_BY_ID["PM_KISAN"]
    profile = {
        "land_ownership": True,
        "occupation": "farmer",
        "is_land_cultivable": True,
        "land_in_own_name": "yes",
        "land_cutoff_compliant": "before_feb_2019",
        "pmkisan_ekyc_status": "both_completed",
        "is_income_tax_payer": False,
        "is_govt_employee": False,
        "monthly_pension": 0,
    }
    res = engine.evaluate_scheme(
        scheme["id"], scheme["name"], scheme["name_hi"], scheme["rule_definition"], profile
    )
    assert res.status == "ELIGIBLE"
    assert len(res.conditions_passed) >= 5
    assert res.conditions_failed == []
    assert res.exclusions_triggered == []

    # Pending eKYC transitions PM-KISAN cleanly to NEEDS_VERIFICATION instead of ELIGIBLE or NOT_ELIGIBLE
    pending_profile = {**profile, "pmkisan_ekyc_status": "registration_only"}
    res_pending = engine.evaluate_scheme(
        scheme["id"], scheme["name"], scheme["name_hi"], scheme["rule_definition"], pending_profile
    )
    assert res_pending.status == "NEEDS_VERIFICATION"
    assert "pmkisan.gov.in" in (res_pending.verification_portal or "")


def test_pm_kisan_hard_exclusion_income_tax_payer():
    scheme = RULES_BY_ID["PM_KISAN"]
    profile = {
        "land_ownership": True,
        "occupation": "farmer",
        "is_income_tax_payer": True,
        "is_govt_employee": False,
        "monthly_pension": 0,
    }
    res = engine.evaluate_scheme(
        scheme["id"], scheme["name"], scheme["name_hi"], scheme["rule_definition"], profile
    )
    assert res.status == "NOT_ELIGIBLE"
    assert len(res.exclusions_triggered) == 1
    assert "Income tax payer" in res.exclusions_triggered[0]


def test_missing_information_yields_potentially_eligible_not_failure():
    scheme = RULES_BY_ID["PM_KISAN"]
    # Farmer owns land, but tax payer & govt employee status are missing (None)
    profile = {
        "land_ownership": True,
        "occupation": "farmer",
    }
    res = engine.evaluate_scheme(
        scheme["id"], scheme["name"], scheme["name_hi"], scheme["rule_definition"], profile
    )
    assert res.status == "POTENTIALLY_ELIGIBLE"
    assert res.conditions_failed == []
    assert len(res.missing_information) >= 1


def test_apy_age_boundaries_and_tax_exclusion():
    scheme = RULES_BY_ID["ATAL_PENSION"]

    # Boundary: age 18 -> eligible
    res_18 = engine.evaluate_scheme(
        scheme["id"],
        scheme["name"],
        scheme["name_hi"],
        scheme["rule_definition"],
        {"age": 18, "has_bank_account": True, "is_income_tax_payer": False},
    )
    assert res_18.status == "ELIGIBLE"

    # Boundary: age 40 -> eligible
    res_40 = engine.evaluate_scheme(
        scheme["id"],
        scheme["name"],
        scheme["name_hi"],
        scheme["rule_definition"],
        {"age": 40, "has_bank_account": True, "is_income_tax_payer": False},
    )
    assert res_40.status == "ELIGIBLE"

    # Boundary: age 41 -> not eligible
    res_41 = engine.evaluate_scheme(
        scheme["id"],
        scheme["name"],
        scheme["name_hi"],
        scheme["rule_definition"],
        {"age": 41, "has_bank_account": True, "is_income_tax_payer": False},
    )
    assert res_41.status == "NOT_ELIGIBLE"

    # Exclusion: tax payer aged 30 -> not eligible
    res_tax = engine.evaluate_scheme(
        scheme["id"],
        scheme["name"],
        scheme["name_hi"],
        scheme["rule_definition"],
        {"age": 30, "has_bank_account": True, "is_income_tax_payer": True},
    )
    assert res_tax.status == "NOT_ELIGIBLE"
    assert len(res_tax.exclusions_triggered) == 1


def test_pmay_income_boundary_and_pucca_house_exclusion():
    scheme = RULES_BY_ID["PMAY_U_2"]

    # Exactly 900000 -> eligible
    res_ok = engine.evaluate_scheme(
        scheme["id"],
        scheme["name"],
        scheme["name_hi"],
        scheme["rule_definition"],
        {"urban_or_rural": "urban", "annual_income": 900000, "owns_pucca_house": False},
    )
    assert res_ok.status == "ELIGIBLE"

    # 900001 -> not eligible
    res_over = engine.evaluate_scheme(
        scheme["id"],
        scheme["name"],
        scheme["name_hi"],
        scheme["rule_definition"],
        {"urban_or_rural": "urban", "annual_income": 900001, "owns_pucca_house": False},
    )
    assert res_over.status == "NOT_ELIGIBLE"

    # Owns pucca house -> not eligible
    res_pucca = engine.evaluate_scheme(
        scheme["id"],
        scheme["name"],
        scheme["name_hi"],
        scheme["rule_definition"],
        {"urban_or_rural": "urban", "annual_income": 250000, "owns_pucca_house": True},
    )
    assert res_pucca.status == "NOT_ELIGIBLE"


def test_or_and_nested_conditions_pm_jay_and_ssy():
    pmjay = RULES_BY_ID["PM_JAY"]
    # 72-year-old senior citizen is eligible regardless of urban/rural or BPL
    res_72 = engine.evaluate_scheme(
        pmjay["id"], pmjay["name"], pmjay["name_hi"], pmjay["rule_definition"], {"age": 72}
    )
    assert res_72.status == "ELIGIBLE"

    # Urban domestic worker (<70) passes occupation check but requires official NHA database verification
    res_urban_worker = engine.evaluate_scheme(
        pmjay["id"],
        pmjay["name"],
        pmjay["name_hi"],
        pmjay["rule_definition"],
        {"age": 35, "urban_or_rural": "urban", "occupation": "domestic_worker"},
    )
    assert res_urban_worker.status == "NEEDS_VERIFICATION"
    assert "beneficiary.nha.gov.in" in (res_urban_worker.verification_portal or "")

    # Sukanya Samriddhi: girl child under 10 OR parent with girl child under 10
    ssy = RULES_BY_ID["SUKANYA_SAMRIDDHI"]
    res_girl = engine.evaluate_scheme(
        ssy["id"], ssy["name"], ssy["name_hi"], ssy["rule_definition"], {"gender": "female", "age": 7}
    )
    assert res_girl.status == "ELIGIBLE"


def test_hindi_explanation_generation():
    scheme = RULES_BY_ID["PM_USP_CSSS"]
    res = engine.evaluate_scheme(
        scheme["id"],
        scheme["name"],
        scheme["name_hi"],
        scheme["rule_definition"],
        {
            "annual_income": 300000,
            "is_enrolled_fulltime_degree": True,
            "class12_above_80_percentile": True,
            "availing_other_scholarship": False,
        },
        language="hi",
    )
    assert res.status == "ELIGIBLE"
    assert "पीएम-यूएसपी" in res.explanation
    assert "प्रारंभिक पात्रता आकलन" in res.disclaimer


def test_empty_profile_never_marks_ineligible():
    for scheme in RULES_BY_ID.values():
        res = engine.evaluate_scheme(
            scheme["id"],
            scheme["name"],
            scheme["name_hi"],
            scheme["rule_definition"],
            {},
        )
        assert res.status == "POTENTIALLY_ELIGIBLE", f"{scheme['id']} failed empty profile test"
        assert res.conditions_failed == []
        assert len(res.missing_information) >= 1


def test_boolean_in_numeric_field_and_not_and_relevant_when():
    # Boolean `True` must NOT be coerced to 1.0 in numeric comparison
    res_bool_age = engine.evaluate_scheme(
        "ATAL_PENSION",
        "Atal Pension Yojana (APY)",
        "अटल पेंशन योजना",
        RULES_BY_ID["ATAL_PENSION"]["rule_definition"],
        {"age": True, "has_bank_account": True, "is_income_tax_payer": False},
    )
    assert res_bool_age.status == "POTENTIALLY_ELIGIBLE"

    # Custom rule with NOT, not_in, and relevant_when
    custom_rule = {
        "inclusion": {
            "logic": "AND",
            "conditions": [
                {
                    "field": "state",
                    "operator": "not_in",
                    "value": ["ExcludedState"],
                    "description": "State is eligible",
                },
                {
                    "logic": "NOT",
                    "description": "Must not be a corporate entity",
                    "condition": {"field": "is_corporate", "operator": "eq", "value": True},
                },
                {
                    "relevant_when": {"field": "occupation", "operator": "eq", "value": "farmer"},
                    "field": "land_ownership",
                    "operator": "eq",
                    "value": True,
                    "description": "Farmer owns land",
                },
            ],
        },
        "exclusion": [],
    }
    res_custom = engine.evaluate_scheme(
        "CUSTOM", "Custom", "कस्टम", custom_rule, {"state": "Uttar Pradesh", "is_corporate": False, "occupation": "student"}
    )
    assert res_custom.status == "ELIGIBLE"


def test_svanidhi_and_nsp_exclusion_edge_cases():
    svanidhi = RULES_BY_ID["PM_SVANIDHI"]
    # Urban street vendor missing CoV -> POTENTIALLY_ELIGIBLE
    res_missing_cov = engine.evaluate_scheme(
        svanidhi["id"],
        svanidhi["name"],
        svanidhi["name_hi"],
        svanidhi["rule_definition"],
        {"occupation": "street_vendor", "urban_or_rural": "urban"},
    )
    assert res_missing_cov.status == "POTENTIALLY_ELIGIBLE"

    # NSP student already availing another scholarship -> NOT_ELIGIBLE via hard exclusion
    nsp = RULES_BY_ID["PM_USP_CSSS"]
    res_nsp_ex = engine.evaluate_scheme(
        nsp["id"],
        nsp["name"],
        nsp["name_hi"],
        nsp["rule_definition"],
        {
            "annual_income": 200000,
            "is_enrolled_fulltime_degree": True,
            "class12_above_80_percentile": True,
            "availing_other_scholarship": True,
        },
    )
    assert res_nsp_ex.status == "NOT_ELIGIBLE"
    assert len(res_nsp_ex.exclusions_triggered) == 1
    assert res_nsp_ex.missing_count == len(res_nsp_ex.missing_information)


def test_missing_count_consistency_and_aif_pmkisan_safeguards():
    # Missing-information count must ALWAYS equal len(missing_information) across all schemes
    for scheme in RULES_BY_ID.values():
        res = engine.evaluate_scheme(
            scheme["id"],
            scheme["name"],
            scheme["name_hi"],
            scheme["rule_definition"],
            {"age": 28, "annual_income": 150000, "state": "Madhya Pradesh", "urban_or_rural": "rural"},
        )
        assert res.missing_count == len(res.missing_information), f"{scheme['id']} missing_count mismatch"

    # AIF must NEVER be marked ELIGIBLE merely for age=28 + farmer occupation without project details
    aif = RULES_BY_ID["AGRI_INFRA_FUND"]
    res_aif = engine.evaluate_scheme(
        aif["id"],
        aif["name"],
        aif["name_hi"],
        aif["rule_definition"],
        {"age": 28, "occupation": "farmer", "land_ownership": True, "annual_income": 150000},
    )
    assert res_aif.status == "POTENTIALLY_ELIGIBLE"
    assert res_aif.missing_count >= 3

    # PM-KISAN with land in father's name (father_or_family) must NOT mark ELIGIBLE
    pm_kisan = RULES_BY_ID["PM_KISAN"]
    res_father_land = engine.evaluate_scheme(
        pm_kisan["id"],
        pm_kisan["name"],
        pm_kisan["name_hi"],
        pm_kisan["rule_definition"],
        {
            "occupation": "farmer",
            "land_ownership": True,
            "land_in_own_name": "father_or_family",
            "is_land_cultivable": True,
            "land_cutoff_compliant": "inherited",
            "family_exclusion_applies": False,
            "pmkisan_ekyc_status": "both_completed",
        },
    )
    assert res_father_land.status == "POTENTIALLY_ELIGIBLE"
    assert any("own name" in m.lower() or "father" in m.lower() or "family" in m.lower() for m in res_father_land.missing_information)
