"""Eligibility checking and reasoning engine Pydantic schemas."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.scheme import RequiredDocumentOut

EligibilityStatus = Literal["ELIGIBLE", "POTENTIALLY_ELIGIBLE", "NOT_ELIGIBLE", "NEEDS_VERIFICATION"]


class EligibilityProfileInput(BaseModel):
    """Structured citizen profile submitted to the deterministic eligibility engine."""

    age: Optional[int] = Field(default=None, ge=0, le=120)
    annual_income: Optional[float] = Field(default=None, ge=0)
    state: Optional[str] = None
    district: Optional[str] = None
    occupation: Optional[str] = None
    employment_status: Optional[str] = None
    education: Optional[str] = None
    gender: Optional[str] = None
    social_category: Optional[str] = None
    disability_status: Optional[bool] = None
    marital_status: Optional[str] = None
    land_ownership: Optional[bool] = None
    is_income_tax_payer: Optional[bool] = None
    owns_pucca_house: Optional[bool] = None

    # Scheme-specific optional conditional attributes
    has_girl_child_under_10: Optional[bool] = None
    girl_child_age: Optional[int] = Field(default=None, ge=0, le=18)
    is_street_vendor: Optional[bool] = None
    has_vending_certificate: Optional[bool] = None
    is_enrolled_fulltime_degree: Optional[bool] = None
    class12_above_80_percentile: Optional[bool] = None
    is_bpl_or_secc: Optional[bool] = None
    urban_or_rural: Optional[str] = None
    is_govt_employee: Optional[bool] = None
    monthly_pension: Optional[float] = Field(default=None, ge=0)
    has_bank_account: Optional[bool] = None
    availing_other_scholarship: Optional[bool] = None
    is_land_cultivable: Optional[bool] = None
    land_in_own_name: Optional[str] = None  # "yes" | "no" | "joint"
    land_cutoff_compliant: Optional[str] = None  # "before_feb_2019" | "after_feb_2019" | "inherited" | "not_sure"
    pmkisan_ekyc_status: Optional[str] = None  # "both_completed" | "registration_only" | "neither" | "not_sure"
    owns_excess_irrigated_land: Optional[bool] = None
    awaas_plus_listed: Optional[bool] = None
    has_housing_deprivation: Optional[bool] = None
    girl_child_savings_intent: Optional[bool] = None
    has_agri_infra_project: Optional[bool] = None
    agri_infra_project_type: Optional[str] = None
    agri_infra_estimated_investment: Optional[float] = Field(default=None, ge=0)
    agri_infra_entity_type: Optional[str] = None
    wants_skill_or_employment: Optional[bool] = None
    pmkusum_component_interest: Optional[str] = None
    has_irrigation_or_pump_need: Optional[bool] = None
    pmkusum_state_window_verified: Optional[bool] = None
    extra_attributes: Dict[str, Any] = Field(default_factory=dict)

    def to_flat_dict(self) -> Dict[str, Any]:
        """Flatten standard fields and extra_attributes into a single lookup dictionary."""
        data = self.model_dump(exclude={"extra_attributes"})
        if self.extra_attributes:
            data.update(self.extra_attributes)
        return data


class EligibilityCheckRequest(BaseModel):
    profile: EligibilityProfileInput
    scheme_ids: Optional[List[str]] = None
    state_filter: Optional[str] = None
    category_filter: Optional[str] = None
    language: str = Field(default="en", pattern="^(en|hi|bn|te|mr|ta|gu|kn|ml|pa|or|as|ur)$")
    include_ai_explanation: bool = True
    save_to_profile: bool = True


class SchemeEligibilityResult(BaseModel):
    scheme_id: str
    scheme_name: str
    scheme_name_hi: str
    category: str
    benefits: str
    status: EligibilityStatus
    conditions_passed: List[str]
    conditions_failed: List[str]
    missing_information: List[str]
    missing_count: int = 0
    exclusions_triggered: List[str] = []
    explanation: str
    ai_explanation: Optional[str] = None
    recommended_action: Optional[str] = None
    verification_reason: Optional[str] = None
    verification_portal: Optional[str] = None
    required_documents: List[RequiredDocumentOut] = []
    official_url: str
    rule_source: str
    verification_status: str
    last_verified_at: datetime
    disclaimer: str


class EligibilityCheckResponse(BaseModel):
    checked_at: datetime
    language: str
    total_evaluated: int
    eligible: List[SchemeEligibilityResult]
    potentially_eligible: List[SchemeEligibilityResult]
    needs_verification: List[SchemeEligibilityResult] = []
    not_eligible: List[SchemeEligibilityResult]


class EligibilityHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    profile_snapshot: Dict[str, Any]
    results_summary: List[Dict[str, Any]]
    created_at: datetime
