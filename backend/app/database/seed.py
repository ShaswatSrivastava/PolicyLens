"""Verified Indian Government Scheme seed dataset and database initializer."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.eligibility import EligibilityRule
from app.models.scheme import RequiredDocument, Scheme
from app.models.user import User, UserProfile

VERIFIED_AT = datetime(2026, 12, 1, 0, 0, 0, tzinfo=timezone.utc)


SCHEMES_SEED: List[Dict[str, Any]] = [
    {
        "id": "PM_KISAN",
        "name": "Pradhan Mantri Kisan Samman Nidhi (PM-KISAN)",
        "name_hi": "प्रधानमंत्री किसान सम्मान निधि (पीएम-किसान)",
        "short_description": "Direct income support of ₹6,000 per year in three equal installments to eligible landholding farmer families.",
        "short_description_hi": "पात्र भूमिधारक किसान परिवारों को तीन समान किस्तों में ₹6,000 प्रति वर्ष की प्रत्यक्ष आय सहायता।",
        "description": (
            "PM-KISAN is a Central Sector scheme by the Government of India providing annual income support "
            "of ₹6,000 to all eligible landholding farmer families (husband, wife, and minor children) across India, "
            "transferred directly to Aadhaar-seeded bank accounts via Direct Benefit Transfer (DBT)."
        ),
        "description_hi": (
            "पीएम-किसान भारत सरकार की एक केंद्रीय क्षेत्र योजना है जो देश भर के सभी पात्र भूमिधारक किसान परिवारों "
            "(पति, पत्नी और नाबालिग बच्चे) को ₹6,000 की वार्षिक आय सहायता प्रदान करती है, जिसे डीबीटी के माध्यम से "
            "सीधे आधार-सीडेड बैंक खातों में भेजा जाता है।"
        ),
        "department": "Ministry of Agriculture & Farmers Welfare",
        "government_level": "Central",
        "state_name": "All India",
        "category": "Agriculture",
        "benefit_type": "Cash Transfer",
        "target_beneficiaries": "Landholding Farmer Families",
        "benefits": "₹6,000 per year in 3 equal installments of ₹2,000 every 4 months via DBT.",
        "benefits_hi": "डीबीटी के माध्यम से हर 4 महीने में ₹2,000 की 3 समान किस्तों में ₹6,000 प्रति वर्ष।",
        "eligibility_summary": "Farmer families owning cultivable land per state/UT records, excluding higher-income taxpayers, regular govt officers, and registered professionals.",
        "eligibility_summary_hi": "राज्य/केंद्र शासित प्रदेश के रिकॉर्ड के अनुसार कृषि योग्य भूमि वाले किसान परिवार (आयकर दाता, सरकारी अधिकारी और पंजीकृत पेशेवर अपवर्जित)।",
        "exclusion_summary": [
            "Institutional landholders (trusts, companies).",
            "Former/present holders of constitutional posts, Ministers, MPs, MLAs, Mayors.",
            "Serving or retired Central/State Government officers/employees and PSU staff (Group D / MTS exempted).",
            "Retired pensioners receiving monthly pension of ₹10,000 or more (excluding Group D / MTS).",
            "Any family member who paid Income Tax in the last assessment year.",
            "Registered practicing professionals: Doctors, Engineers, Lawyers, CAs, Architects.",
        ],
        "application_process": [
            "Visit the official PM-KISAN portal (pmkisan.gov.in) and open 'Farmers Corner'.",
            "Select 'New Farmer Registration' and enter Aadhaar number and state details.",
            "Upload/verify cultivable landholding details (Khatauni/Khasra) and bank account details.",
            "Complete mandatory Aadhaar e-KYC online via OTP or at the nearest CSC center.",
            "Track application and installment status under 'Know Your Status' on pmkisan.gov.in.",
        ],
        "important_dates": "Ongoing year-round registration (installments released every 4 months)",
        "official_url": "https://pmkisan.gov.in",
        "is_featured": True,
        "rule_source": "https://pmkisan.gov.in (PM-KISAN Official Operational Guidelines)",
        "verification_status": "VERIFIED",
        "rule_definition": {
            "inclusion": {
                "logic": "AND",
                "conditions": [
                    {
                        "field": "land_ownership",
                        "operator": "eq",
                        "value": True,
                        "description": "Family owns land as per state/UT land records",
                        "description_hi": "परिवार के पास राज्य/केंद्र शासित प्रदेश के रिकॉर्ड के अनुसार भूमि है",
                        "missing_prompt": "Confirm whether your family owns agricultural land",
                        "missing_prompt_hi": "पुष्टि करें कि क्या आपके परिवार के पास कृषि भूमि है",
                    },
                    {
                        "field": "occupation",
                        "operator": "in",
                        "value": ["farmer", "agriculture", "cultivator"],
                        "description": "Primary occupation is farming / agriculture",
                        "description_hi": "मुख्य व्यवसाय खेती / कृषि है",
                        "missing_prompt": "Specify your primary occupation (e.g., Farmer)",
                        "missing_prompt_hi": "अपना मुख्य व्यवसाय बताएं (जैसे किसान)",
                    },
                    {
                        "field": "is_land_cultivable",
                        "operator": "eq",
                        "value": True,
                        "description": "Land is cultivable agricultural land",
                        "description_hi": "भूमि कृषि योग्य (खेती लायक) है",
                        "missing_prompt": "Confirm whether your land is cultivable agricultural land",
                        "missing_prompt_hi": "पुष्टि करें कि आपकी भूमि खेती योग्य कृषि भूमि है या नहीं",
                    },
                    {
                        "field": "land_in_own_name",
                        "operator": "in",
                        "value": ["yes", "joint", True],
                        "clarification_values": ["father_or_family"],
                        "description": "Agricultural land is recorded in the applicant's own name or eligible joint family records (if registered only in a parent/father's name, the father/registered landholder family unit applies rather than an adult child separately)",
                        "description_hi": "कृषि भूमि आवेदक के अपने नाम या संयुक्त परिवार के रिकॉर्ड में दर्ज है (यदि भूमि केवल पिता/माता के नाम है, तो वयस्क संतान अलग से पंजीकृत लाभार्थी नहीं मानी जाती)",
                        "missing_prompt": "Confirm whether agricultural land is registered in your own name (vs. father's or another family member's name)",
                        "missing_prompt_hi": "पुष्टि करें कि कृषि भूमि आपके अपने नाम दर्ज है या पिता/परिवार के किसी अन्य सदस्य के नाम",
                        "clarification_prompt": "Land is currently reported in father's/family member's name — clarify whether your name is in joint RoR/mutation records or whether your father should apply as the registered landholder",
                        "clarification_prompt_hi": "भूमि पिता/परिवार के किसी सदस्य के नाम बताई गई है — स्पष्ट करें कि क्या आपका नाम संयुक्त खतौनी में है या पिता पंजीकृत भू-धारक के रूप में आवेदन करेंगे",
                    },
                    {
                        "field": "land_cutoff_compliant",
                        "operator": "in",
                        "value": ["before_feb_2019", "inherited", True],
                        "description": "Land ownership complies with PM-KISAN cut-off / inheritance guidelines (acquired before 1 Feb 2019 or inherited)",
                        "description_hi": "भूमि स्वामित्व 1 फरवरी 2019 की समय-सीमा या उत्तराधिकार नियम के अनुरूप है",
                        "missing_prompt": "Specify when you acquired ownership of the land (before 1 Feb 2019 or inherited)",
                        "missing_prompt_hi": "बताएं कि आपने भूमि का स्वामित्व कब प्राप्त किया (1 फरवरी 2019 से पहले या विरासत)",
                    },
                ],
            },
            "exclusion": [
                {
                    "field": "is_income_tax_payer",
                    "operator": "eq",
                    "value": True,
                    "description": "Excluded: Income tax payer in the last assessment year",
                    "description_hi": "अपवर्जित: पिछले आकलन वर्ष में आयकर दाता",
                    "missing_prompt": "Confirm whether any family member pays income tax",
                    "missing_prompt_hi": "पुष्टि करें कि परिवार का कोई सदस्य आयकर दाता है या नहीं",
                    "not_excluded_label": "Not an income tax payer",
                    "not_excluded_label_hi": "आयकर दाता नहीं हैं",
                },
                {
                    "field": "is_govt_employee",
                    "operator": "eq",
                    "value": True,
                    "description": "Excluded: Serving or retired government officer/employee (non-MTS)",
                    "description_hi": "अपवर्जित: सेवारत या सेवानिवृत्त सरकारी अधिकारी/कर्मचारी",
                    "missing_prompt": "Confirm whether you are a serving/retired government officer",
                    "missing_prompt_hi": "पुष्टि करें कि आप सरकारी अधिकारी/कर्मचारी हैं या नहीं",
                    "not_excluded_label": "Not an excluded government officer",
                    "not_excluded_label_hi": "अपवर्जित सरकारी अधिकारी नहीं हैं",
                },
                {
                    "field": "monthly_pension",
                    "operator": "gte",
                    "value": 10000,
                    "description": "Excluded: Monthly pension of ₹10,000 or more",
                    "description_hi": "अपवर्जित: ₹10,000 या उससे अधिक की मासिक पेंशन",
                    "missing_prompt": "Confirm monthly pension amount (if retired) is below ₹10,000",
                    "missing_prompt_hi": "पुष्टि करें कि मासिक पेंशन (यदि सेवानिवृत्त हैं) ₹10,000 से कम है",
                    "not_excluded_label": "Monthly pension below ₹10,000 threshold",
                    "not_excluded_label_hi": "मासिक पेंशन ₹10,000 की सीमा से कम है",
                },
                {
                    "field": "occupation",
                    "operator": "in",
                    "value": ["doctor", "engineer", "lawyer", "chartered_accountant", "architect"],
                    "description": "Excluded: Registered practicing professional (Doctor/Engineer/Lawyer/CA/Architect)",
                    "description_hi": "अपवर्जित: पंजीकृत पेशेवर (डॉक्टर/इंजीनियर/वकील/सीए/आर्किटेक्ट)",
                    "not_excluded_label": "Not an excluded registered professional",
                    "not_excluded_label_hi": "अपवर्जित पंजीकृत पेशेवर श्रेणी में नहीं",
                },
            ],
            "verification": {
                "completed_when_eq_field": "pmkisan_ekyc_status",
                "completed_when_eq_value": "both_completed",
                "portal_url": "https://pmkisan.gov.in",
                "reason": "Mandatory PM-KISAN registration and Aadhaar eKYC completion must be verified on pmkisan.gov.in.",
                "reason_hi": "pmkisan.gov.in पर पीएम-किसान पंजीकरण और आधार eKYC पूर्ण होना सत्यापित करना आवश्यक है।",
            },
        },
        "documents": [
            ("Aadhaar Card", "आधार कार्ड", "Mandatory for identity verification and e-KYC.", True, None),
            ("Land Ownership Records (Khatauni / Khasra)", "भूमि स्वामित्व दस्तावेज़ (खतौनी / खसरा)", "Proof of cultivable landholding in the applicant's or family's name.", True, None),
            ("Aadhaar-seeded Bank Account Details", "आधार-सीडेड बैंक खाता विवरण", "Active bank account linked with Aadhaar (NPCI mapped) for DBT.", True, None),
            ("Mobile Number", "मोबाइल नंबर", "Linked with Aadhaar for OTP-based e-KYC and status alerts.", True, None),
        ],
    },
    {
        "id": "PM_JAY",
        "name": "Ayushman Bharat Pradhan Mantri Jan Arogya Yojana (AB PM-JAY)",
        "name_hi": "आयुष्मान भारत प्रधानमंत्री जन आरोग्य योजना (पीएम-जेएवाई)",
        "short_description": "Cashless health insurance cover of up to ₹5 lakh per family per year for secondary and tertiary hospitalization.",
        "short_description_hi": "द्वितीयक और तृतीयक अस्पताल में भर्ती के लिए प्रति परिवार प्रति वर्ष ₹5 लाख तक का कैशलेस स्वास्थ्य बीमा कवर।",
        "description": (
            "AB PM-JAY is the world's largest publicly funded health assurance scheme, offering ₹5 lakh per family "
            "per year for cashless, paperless hospitalization at empanelled public and private hospitals across India. "
            "Eligibility is based on SECC 2011 rural deprivation and urban occupational categories, plus universal coverage "
            "for all senior citizens aged 70 years and above."
        ),
        "description_hi": (
            "एबी पीएम-जेएवाई दुनिया की सबसे बड़ी सरकारी स्वास्थ्य सुरक्षा योजना है, जो देश भर के सूचीबद्ध सरकारी और निजी अस्पतालों में "
            "कैशलेस और पेपरलेस इलाज के लिए प्रति परिवार प्रति वर्ष ₹5 लाख तक का कवर देती है। पात्रता SECC 2011 मानदंडों और "
            "70 वर्ष या उससे अधिक आयु के सभी वरिष्ठ नागरिकों के लिए सार्वभौमिक कवरेज पर आधारित है।"
        ),
        "department": "National Health Authority (Ministry of Health & Family Welfare)",
        "government_level": "Central",
        "state_name": "All India",
        "category": "Healthcare",
        "benefit_type": "Health Insurance",
        "target_beneficiaries": "SECC 2011 Deprived Households & Senior Citizens (70+)",
        "benefits": "Up to ₹5,00,000 per family per year cashless hospitalization cover (no family size cap; pre-existing conditions covered from day 1).",
        "benefits_hi": "प्रति परिवार प्रति वर्ष ₹5,00,000 तक का कैशलेस अस्पताल भर्ती कवर (परिवार के आकार की कोई सीमा नहीं; पहले दिन से पुरानी बीमारियां कवर)।",
        "eligibility_summary": "Eligible if listed in SECC 2011 rural deprivation/urban occupational categories, or if aged 70 years and above (regardless of income).",
        "eligibility_summary_hi": "यदि SECC 2011 ग्रामीण/शहरी मानदंडों में शामिल हैं, या आयु 70 वर्ष या उससे अधिक है (आय की परवाह किए बिना) तो पात्र।",
        "exclusion_summary": [
            "Families not covered under SECC 2011 / state extension database and below 70 years of age must check eligibility on beneficiary.nha.gov.in.",
        ],
        "application_process": [
            "Visit beneficiary.nha.gov.in or open the official Ayushman App.",
            "Log in using your mobile number and OTP authentication.",
            "Search your family record by State, District, Aadhaar Number, Ration Card, or Name.",
            "For citizens aged 70+, complete senior citizen Vay Vandana e-KYC directly using Aadhaar.",
            "Download your Ayushman Card after e-KYC approval.",
        ],
        "important_dates": "Ongoing year-round enrollment and card generation",
        "official_url": "https://pmjay.gov.in",
        "is_featured": True,
        "rule_source": "https://pmjay.gov.in & https://beneficiary.nha.gov.in",
        "verification_status": "VERIFIED",
        "rule_definition": {
            "inclusion": {
                "logic": "OR",
                "description": "Meets SECC 2011 rural/urban eligibility criteria OR senior citizen 70+ universal criterion",
                "description_hi": "SECC 2011 ग्रामीण/शहरी पात्रता मानदंड या 70+ वरिष्ठ नागरिक सार्वभौमिक मानदंड पूरा करता है",
                "conditions": [
                    {
                        "field": "age",
                        "operator": "gte",
                        "value": 70,
                        "description": "Senior citizen aged 70 years or above (universal AB PM-JAY coverage)",
                        "description_hi": "70 वर्ष या उससे अधिक आयु के वरिष्ठ नागरिक (सार्वभौमिक पीएम-जेएवाई कवरेज)",
                    },
                    {
                        "field": "is_bpl_or_secc",
                        "operator": "eq",
                        "value": True,
                        "description": "Household is included in SECC 2011 / BPL / eligible Ration Card database",
                        "description_hi": "परिवार SECC 2011 / बीपीएल / पात्र राशन कार्ड डेटाबेस में शामिल है",
                    },
                    {
                        "logic": "AND",
                        "conditions": [
                            {
                                "field": "urban_or_rural",
                                "operator": "eq",
                                "value": "urban",
                                "description": "Resides in an urban area",
                                "description_hi": "शहरी क्षेत्र में निवास",
                            },
                            {
                                "field": "occupation",
                                "operator": "in",
                                "value": [
                                    "street_vendor",
                                    "domestic_worker",
                                    "construction_worker",
                                    "driver",
                                    "sanitation_worker",
                                    "artisan",
                                    "ragpicker",
                                    "daily_wage_laborer",
                                ],
                                "description": "Works in one of the SECC 2011 eligible urban occupational categories",
                                "description_hi": "SECC 2011 की पात्र शहरी व्यावसायिक श्रेणियों में कार्यरत",
                            },
                        ],
                    },
                    {
                        "logic": "AND",
                        "conditions": [
                            {
                                "field": "urban_or_rural",
                                "operator": "eq",
                                "value": "rural",
                                "description": "Resides in a rural area",
                                "description_hi": "ग्रामीण क्षेत्र में निवास",
                            },
                            {
                                "logic": "OR",
                                "description": "Meets rural SC/ST or housing deprivation category under SECC 2011",
                                "description_hi": "SECC 2011 के तहत ग्रामीण SC/ST या आवास वंचित श्रेणी",
                                "conditions": [
                                    {
                                        "field": "social_category",
                                        "operator": "in",
                                        "value": ["SC", "ST"],
                                        "description": "Rural SC/ST household priority under SECC 2011",
                                        "description_hi": "SECC 2011 के तहत ग्रामीण अनुसूचित जाति/जनजाति परिवार",
                                    },
                                    {
                                        "field": "has_housing_deprivation",
                                        "operator": "eq",
                                        "value": True,
                                        "description": "Rural household meeting SECC housing/deprivation criteria",
                                        "description_hi": "SECC आवास/वंचित मानदंड पूरा करने वाला ग्रामीण परिवार",
                                    },
                                ],
                            },
                        ],
                    },
                ],
            },
            "exclusion": [],
            "verification": {
                "required": True,
                "on_unknown_with_profile": True,
                "skip_when": {
                    "field": "age",
                    "operator": "gte",
                    "value": 70,
                },
                "portal_url": "https://beneficiary.nha.gov.in",
                "reason": "PM-JAY eligibility depends on official SECC 2011 deprivation / household / SC-ST / state beneficiary database lookup (not income alone). Verify your family record on beneficiary.nha.gov.in.",
                "reason_hi": "PM-JAY पात्रता केवल आय पर नहीं बल्कि आधिकारिक SECC 2011 वंचित मानदंड / राज्य लाभार्थी डेटाबेस पर निर्भर करती है। कृपया beneficiary.nha.gov.in पर जांचें।",
            },
        },
        "documents": [
            ("Aadhaar Card", "आधार कार्ड", "Mandatory for identity verification and biometric/OTP e-KYC.", True, None),
            ("Ration Card / Family ID", "राशन कार्ड / फैमिली आईडी", "Used to link family members in the SECC database.", False, "Applicable for SECC/state ration card families"),
            ("Aadhaar-linked Mobile Number", "आधार से जुड़ा मोबाइल नंबर", "Required for OTP authentication on beneficiary.nha.gov.in.", True, None),
            ("Proof of Age (Aadhaar)", "आयु प्रमाण (आधार)", "Required for citizens aged 70+ under universal senior citizen enrollment.", False, "Required for 70+ senior citizen enrollment"),
        ],
    },
    {
        "id": "PMAY_U_2",
        "name": "Pradhan Mantri Awas Yojana – Urban 2.0 (PMAY-U 2.0)",
        "name_hi": "प्रधानमंत्री आवास योजना – शहरी 2.0 (पीएमएवाई-यू 2.0)",
        "short_description": "Housing assistance and interest subsidy for urban EWS, LIG, and MIG families who do not own a pucca house.",
        "short_description_hi": "शहरी ईडब्ल्यूएस, एलआईजी और एमआईजी परिवारों के लिए आवास सहायता और ब्याज सब्सिडी जिनके पास पक्का मकान नहीं है।",
        "description": (
            "PMAY-U 2.0 by the Ministry of Housing and Urban Affairs supports 1 crore urban poor and middle-class "
            "families (2024–2029) across four verticals: Beneficiary Led Construction (BLC), Affordable Housing in "
            "Partnership (AHP), Interest Subsidy Scheme (ISS), and Affordable Rental Housing (ARH)."
        ),
        "description_hi": (
            "आवासन और शहरी कार्य मंत्रालय की पीएमएवाई-यू 2.0 योजना (2024–2029) 1 करोड़ शहरी गरीब और मध्यम वर्गीय परिवारों को "
            "चार घटकों (BLC, AHP, ISS और ARH) के माध्यम से पक्का मकान बनाने या खरीदने के लिए वित्तीय सहायता प्रदान करती है।"
        ),
        "department": "Ministry of Housing and Urban Affairs (MoHUA)",
        "government_level": "Central",
        "state_name": "All India",
        "category": "Housing",
        "benefit_type": "Housing Subsidy",
        "target_beneficiaries": "Urban EWS, LIG & MIG Families without Pucca House",
        "benefits": "Financial assistance under BLC/AHP (for EWS) or Interest Subsidy on home loans under ISS (for EWS/LIG/MIG).",
        "benefits_hi": "बीएलसी/एएचपी (ईडब्ल्यूएस) के तहत वित्तीय सहायता या आईएसएस (ईडब्ल्यूएस/एलआईजी/एमआईजी) के तहत होम लोन पर ब्याज सब्सिडी।",
        "eligibility_summary": "Urban resident family without any pucca house in India, with annual household income up to ₹9,00,000 (EWS ≤₹3L, LIG ≤₹6L, MIG ≤₹9L).",
        "eligibility_summary_hi": "शहरी निवासी परिवार जिसके पास भारत में कहीं भी पक्का मकान न हो, और वार्षिक आय ₹9,00,000 तक हो।",
        "exclusion_summary": [
            "Families already owning a pucca house anywhere in India.",
            "Families who have availed central/state housing scheme subsidy in the past 20 years.",
            "Annual household income exceeding ₹9,00,000.",
        ],
        "application_process": [
            "Check eligibility on the official PMAY-U 2.0 portal (pmay-urban.gov.in).",
            "Select the relevant vertical (BLC, AHP, ISS, or ARH) and submit Aadhaar authentication.",
            "Upload family details, income proof, residence proof, and no-pucca-house declaration.",
            "For Interest Subsidy (ISS), apply through participating Banks / Primary Lending Institutions (PLIs).",
        ],
        "important_dates": "Active 5-year implementation period (2024–2029)",
        "official_url": "https://pmay-urban.gov.in",
        "is_featured": True,
        "rule_source": "https://pmay-urban.gov.in (PMAY-U 2.0 Official Guidelines)",
        "verification_status": "VERIFIED",
        "rule_definition": {
            "inclusion": {
                "logic": "AND",
                "conditions": [
                    {
                        "field": "urban_or_rural",
                        "operator": "eq",
                        "value": "urban",
                        "description": "Resides in an eligible urban statutory town / notified urban area",
                        "description_hi": "पात्र शहरी क्षेत्र / अधिसूचित नगर निकाय में निवास",
                        "missing_prompt": "Specify whether you reside in an Urban or Rural area",
                        "missing_prompt_hi": "बताएं कि आप शहरी क्षेत्र में रहते हैं या ग्रामीण क्षेत्र में",
                    },
                    {
                        "field": "annual_income",
                        "operator": "lte",
                        "value": 900000,
                        "description": "Annual household income does not exceed ₹9,00,000 (EWS/LIG/MIG limit)",
                        "description_hi": "वार्षिक पारिवारिक आय ₹9,00,000 से अधिक नहीं है (EWS/LIG/MIG सीमा)",
                        "missing_prompt": "Provide annual family income to verify EWS/LIG/MIG slab",
                        "missing_prompt_hi": "EWS/LIG/MIG श्रेणी जांचने के लिए वार्षिक पारिवारिक आय दर्ज करें",
                    },
                    {
                        "field": "owns_pucca_house",
                        "operator": "eq",
                        "value": False,
                        "description": "Family does not own a pucca house anywhere in India",
                        "description_hi": "परिवार के पास भारत में कहीं भी पक्का मकान नहीं है",
                        "missing_prompt": "Confirm whether your family already owns a pucca house",
                        "missing_prompt_hi": "पुष्टि करें कि आपके परिवार के पास पहले से पक्का मकान है या नहीं",
                    },
                ],
            },
            "exclusion": [
                {
                    "field": "owns_pucca_house",
                    "operator": "eq",
                    "value": True,
                    "description": "Excluded: Family already owns a pucca house in India",
                    "description_hi": "अपवर्जित: परिवार के पास पहले से ही भारत में पक्का मकान है",
                    "not_excluded_label": "Does not own an existing pucca house",
                    "not_excluded_label_hi": "पहले से कोई पक्का मकान नहीं है",
                }
            ],
        },
        "documents": [
            ("Aadhaar Card of All Family Members", "सभी परिवार के सदस्यों का आधार कार्ड", "Mandatory for beneficiary identification and deduplication.", True, None),
            ("Income Certificate / Salary Slips / ITR", "आय प्रमाण पत्र / वेतन पर्ची / आईटीआर", "Issued by Tehsildar/Revenue Authority or employer/ITR to verify EWS/LIG/MIG slab.", True, None),
            ("Residence / Address Proof", "निवास / पता प्रमाण", "Utility bill, Ration Card, or Voter ID confirming urban residence.", True, None),
            ("Affidavit (No Pucca House Owned)", "शपथ पत्र (कोई पक्का मकान न होने की घोषणा)", "Self-declaration confirming no pucca house owned anywhere in India.", True, None),
            ("Land Ownership Papers / Patta", "भूमि स्वामित्व दस्तावेज़ / पट्टा", "Title deed or patta for the plot.", False, "Required for BLC (Beneficiary Led Construction) vertical only"),
            ("Property Allotment / Sale Agreement", "संपत्ति आवंटन / विक्रय अनुबंध", "Agreement with builder or public housing agency.", False, "Required for AHP/ISS verticals only"),
        ],
    },
    {
        "id": "PM_USP_CSSS",
        "name": "PM-USP Central Sector Scheme of Scholarship (NSP)",
        "name_hi": "पीएम-यूएसपी केंद्रीय क्षेत्र छात्रवृत्ति योजना (एनएसपी)",
        "short_description": "Merit-cum-means scholarship on the National Scholarship Portal for Class 12 top-percentile college and university students.",
        "short_description_hi": "कक्षा 12 में शीर्ष प्रतिशत अंक प्राप्त करने वाले कॉलेज और विश्वविद्यालय के छात्रों के लिए राष्ट्रीय छात्रवृत्ति पोर्टल की छात्रवृत्ति।",
        "description": (
            "Administered by the Department of Higher Education via the National Scholarship Portal (scholarships.gov.in), "
            "this scheme supports meritorious students from families with annual income up to ₹4.5 lakh pursuing regular "
            "undergraduate and postgraduate degree courses."
        ),
        "description_hi": (
            "उच्च शिक्षा विभाग द्वारा राष्ट्रीय छात्रवृत्ति पोर्टल (scholarships.gov.in) के माध्यम से संचालित यह योजना "
            "₹4.5 लाख तक की वार्षिक पारिवारिक आय वाले मेधावी छात्रों को नियमित स्नातक और स्नातकोत्तर पाठ्यक्रमों के लिए सहायता देती है।"
        ),
        "department": "Department of Higher Education, Ministry of Education",
        "government_level": "Central",
        "state_name": "All India",
        "category": "Education",
        "benefit_type": "Scholarship",
        "target_beneficiaries": "Meritorious College & University Students",
        "benefits": "₹12,000 per annum for first 3 years of UG courses; ₹20,000 per annum for 4th/5th year and PG studies.",
        "benefits_hi": "स्नातक के पहले 3 वर्षों के लिए ₹12,000 प्रति वर्ष; चौथे/पांचवें वर्ष और स्नातकोत्तर के लिए ₹20,000 प्रति वर्ष।",
        "eligibility_summary": "Family income ≤ ₹4.5 lakh/year, above 80th percentile in Class XII board exam, pursuing a regular full-time degree course, and not availing another scholarship.",
        "eligibility_summary_hi": "पारिवारिक आय ≤ ₹4.5 लाख/वर्ष, कक्षा 12 में 80वें परसेंटाइल से अधिक अंक, नियमित पूर्णकालिक डिग्री पाठ्यक्रम में नामांकित, और अन्य छात्रवृत्ति न ले रहे हों।",
        "exclusion_summary": [
            "Students enrolled in distance learning, correspondence, or diploma courses.",
            "Students who took a gap year after Class 12.",
            "Students already availing any other scholarship or fee-reimbursement scheme.",
        ],
        "application_process": [
            "Complete One-Time Registration (OTR) on the National Scholarship Portal (scholarships.gov.in).",
            "Select 'PM-USP Central Sector Scheme of Scholarship for College and University Students'.",
            "Fill academic details, Class 12 roll number/board details, and upload income certificate.",
            "Submit application for verification by your college/institution nodal officer.",
        ],
        "important_dates": "Annual application window on scholarships.gov.in (typically July–October; verify active deadline on NSP)",
        "official_url": "https://scholarships.gov.in",
        "is_featured": True,
        "rule_source": "https://scholarships.gov.in (PM-USP CSSS Official Guidelines)",
        "verification_status": "VERIFIED",
        "rule_definition": {
            "inclusion": {
                "logic": "AND",
                "conditions": [
                    {
                        "field": "annual_income",
                        "operator": "lte",
                        "value": 450000,
                        "description": "Gross parental/family annual income does not exceed ₹4,50,000",
                        "description_hi": "पारिवारिक वार्षिक आय ₹4,50,000 से अधिक नहीं है",
                        "missing_prompt": "Provide annual family income to verify the ₹4.5 lakh limit",
                        "missing_prompt_hi": "₹4.5 लाख की सीमा जांचने के लिए वार्षिक पारिवारिक आय दर्ज करें",
                    },
                    {
                        "field": "is_enrolled_fulltime_degree",
                        "operator": "eq",
                        "value": True,
                        "description": "Enrolled in a regular full-time college/university degree course",
                        "description_hi": "मान्यता प्राप्त कॉलेज/विश्वविद्यालय में नियमित पूर्णकालिक डिग्री कोर्स में नामांकित",
                        "missing_prompt": "Confirm whether you are enrolled in a regular full-time degree course",
                        "missing_prompt_hi": "पुष्टि करें कि क्या आप नियमित पूर्णकालिक डिग्री कोर्स में नामांकित हैं",
                    },
                    {
                        "field": "class12_above_80_percentile",
                        "operator": "eq",
                        "value": True,
                        "description": "Scored above 80th percentile in Class XII board examination",
                        "description_hi": "कक्षा 12 की बोर्ड परीक्षा में 80वें परसेंटाइल से अधिक अंक प्राप्त किए हैं",
                        "missing_prompt": "Confirm whether your Class 12 score is above the 80th percentile",
                        "missing_prompt_hi": "पुष्टि करें कि कक्षा 12 में आपके अंक 80वें परसेंटाइल से ऊपर हैं या नहीं",
                    },
                ],
            },
            "exclusion": [
                {
                    "field": "availing_other_scholarship",
                    "operator": "eq",
                    "value": True,
                    "description": "Excluded: Currently availing another scholarship or fee-reimbursement scheme",
                    "description_hi": "अपवर्जित: पहले से किसी अन्य छात्रवृत्ति या शुल्क-प्रतिपूर्ति योजना का लाभ ले रहे हैं",
                    "missing_prompt": "Confirm you are not availing any other scholarship",
                    "missing_prompt_hi": "पुष्टि करें कि आप किसी अन्य छात्रवृत्ति का लाभ नहीं ले रहे हैं",
                    "not_excluded_label": "Not availing any competing scholarship",
                    "not_excluded_label_hi": "कोई अन्य छात्रवृत्ति नहीं ले रहे हैं",
                }
            ],
        },
        "documents": [
            ("Class 12th Marksheet", "कक्षा 12 की अंकतालिका", "Board examination marksheet proving 80th+ percentile eligibility.", True, None),
            ("Valid Family Income Certificate", "वैध पारिवारिक आय प्रमाण पत्र", "Issued by competent State/UT Revenue Authority.", True, None),
            ("Aadhaar Card", "आधार कार्ड", "Required for NSP One-Time Registration (OTR) and DBT.", True, None),
            ("College Admission / Bonafide Certificate", "कॉलेज प्रवेश / बोनाफाइड प्रमाण पत्र", "Proof of regular full-time degree enrollment.", True, None),
            ("Aadhaar-seeded Bank Passbook", "आधार-सीडेड बैंक पासबुक", "Student's active savings account for scholarship DBT.", True, None),
        ],
    },
    {
        "id": "SUKANYA_SAMRIDDHI",
        "name": "Sukanya Samriddhi Yojana (SSY)",
        "name_hi": "सुकन्या समृद्धि योजना (एसएसवाई)",
        "short_description": "Government-backed small savings scheme for a girl child's education and future with 8.2% p.a. interest and EEE tax benefits.",
        "short_description_hi": "बालिका की शिक्षा और भविष्य के लिए 8.2% वार्षिक ब्याज और कर-मुक्त लाभ वाली सरकारी बचत योजना।",
        "description": (
            "Launched under Beti Bachao Beti Padhao, Sukanya Samriddhi Yojana enables parents or legal guardians "
            "to open a dedicated savings account in the name of a girl child below 10 years of age at Post Offices or "
            "authorized banks, with minimum ₹250/year and maximum ₹1.5 lakh/year deposits."
        ),
        "description_hi": (
            "बेटी बचाओ बेटी पढ़ाओ के तहत शुरू की गई सुकन्या समृद्धि योजना माता-पिता या कानूनी अभिभावक को 10 वर्ष से कम आयु की "
            "बालिका के नाम पर डाकघर या अधिकृत बैंक में बचत खाता खोलने की सुविधा देती है, जिसमें न्यूनतम ₹250 और अधिकतम ₹1.5 लाख वार्षिक जमा किए जा सकते हैं।"
        ),
        "department": "Ministry of Finance (National Savings Institute / India Post)",
        "government_level": "Central",
        "state_name": "All India",
        "category": "Women & Child",
        "benefit_type": "Savings & Tax Benefit",
        "target_beneficiaries": "Parents / Guardians of Girl Child (below 10 years)",
        "benefits": "8.2% p.a. compounded annually; Section 80C tax deduction up to ₹1.5 lakh/year; tax-free interest and maturity (EEE).",
        "benefits_hi": "8.2% वार्षिक चक्रवृद्धि ब्याज; धारा 80C के तहत ₹1.5 लाख/वर्ष तक कर छूट; ब्याज और परिपक्वता राशि पूरी तरह कर-मुक्त।",
        "eligibility_summary": "Girl child must be below 10 years of age at account opening; maximum 2 accounts per family (exceptions for twins/triplets).",
        "eligibility_summary_hi": "खाता खोलते समय बालिका की आयु 10 वर्ष से कम होनी चाहिए; प्रति परिवार अधिकतम 2 खाते (जुड़वां/तिड़वां के लिए अपवाद)।",
        "exclusion_summary": [
            "Girl child aged 10 years or above at the time of account opening.",
            "More than two accounts per family (except twin/triplet birth exceptions).",
        ],
        "application_process": [
            "Visit any authorized commercial bank branch or India Post Office.",
            "Fill out the Sukanya Samriddhi Account Opening Form (Form-1).",
            "Submit the girl child's Birth Certificate along with parent/guardian KYC documents.",
            "Make an initial deposit between ₹250 and ₹1,50,000.",
        ],
        "important_dates": "Ongoing year-round account opening; matures 21 years from opening",
        "official_url": "https://www.nsiindia.gov.in",
        "is_featured": False,
        "rule_source": "https://www.nsiindia.gov.in (Ministry of Finance SSY Rules)",
        "verification_status": "VERIFIED",
        "rule_definition": {
            "inclusion": {
                "logic": "OR",
                "description": "Account opened for a girl child under 10 years of age",
                "description_hi": "10 वर्ष से कम आयु की बालिका के लिए खाता",
                "conditions": [
                    {
                        "field": "has_girl_child_under_10",
                        "operator": "eq",
                        "value": True,
                        "description": "Parent/guardian has a girl child under 10 years of age",
                        "description_hi": "माता-पिता/अभिभावक की 10 वर्ष से कम आयु की बालिका है",
                    },
                    {
                        "logic": "AND",
                        "conditions": [
                            {
                                "field": "gender",
                                "operator": "eq",
                                "value": "female",
                                "description": "Applicant is female",
                                "description_hi": "आवेदक महिला/बालिका है",
                            },
                            {
                                "field": "age",
                                "operator": "lt",
                                "value": 10,
                                "description": "Girl child is under 10 years old",
                                "description_hi": "बालिका की आयु 10 वर्ष से कम है",
                            },
                        ],
                    },
                ],
            },
            "exclusion": [],
        },
        "documents": [
            ("Birth Certificate of the Girl Child", "बालिका का जन्म प्रमाण पत्र", "Issued by Municipal Authority / Registrar of Births.", True, None),
            ("Parent / Guardian Identity Proof", "माता-पिता / अभिभावक का पहचान पत्र", "Aadhaar Card, PAN Card, Voter ID, or Driving License.", True, None),
            ("Parent / Guardian Address Proof", "माता-पिता / अभिभावक का पता प्रमाण", "Aadhaar Card, Utility Bill, or Passport.", True, None),
            ("SSY Account Opening Form & Photographs", "एसएसवाई खाता खोलने का फॉर्म और फोटो", "Duly filled Form-1 with passport photos of child and guardian.", True, None),
        ],
    },
    {
        "id": "ATAL_PENSION",
        "name": "Atal Pension Yojana (APY)",
        "name_hi": "अटल पेंशन योजना (एपीवाई)",
        "short_description": "Government-guaranteed monthly pension of ₹1,000 to ₹5,000 starting at age 60 for citizens aged 18–40 who are non-taxpayers.",
        "short_description_hi": "18-40 वर्ष के गैर-आयकरदाता नागरिकों के लिए 60 वर्ष की आयु से ₹1,000 से ₹5,000 तक की गारंटीड मासिक पेंशन योजना।",
        "description": (
            "Regulated by PFRDA, Atal Pension Yojana provides social security to workers in the unorganized sector "
            "and eligible citizens aged 18 to 40 years with a savings bank account, guaranteeing a fixed monthly pension "
            "of ₹1,000 to ₹5,000 upon turning 60."
        ),
        "description_hi": (
            "पीएफआरडीए द्वारा विनियमित अटल पेंशन योजना असंगठित क्षेत्र के श्रमिकों और 18 से 40 वर्ष की आयु के पात्र नागरिकों को "
            "60 वर्ष की आयु के बाद ₹1,000 से ₹5,000 प्रति माह की निश्चित पेंशन प्रदान करती है।"
        ),
        "department": "Pension Fund Regulatory and Development Authority (PFRDA)",
        "government_level": "Central",
        "state_name": "All India",
        "category": "Pension & Social Security",
        "benefit_type": "Pension",
        "target_beneficiaries": "Citizens aged 18–40 (Unorganized Sector / Non-Taxpayers)",
        "benefits": "Guaranteed minimum monthly pension of ₹1,000, ₹2,000, ₹3,000, ₹4,000, or ₹5,000 after age 60.",
        "benefits_hi": "60 वर्ष की आयु के बाद ₹1,000, ₹2,000, ₹3,000, ₹4,000 या ₹5,000 की गारंटीड न्यूनतम मासिक पेंशन।",
        "eligibility_summary": "Indian citizen aged 18 to 40 years with a savings bank/post office account, and not an income tax payer (effective Oct 1, 2022).",
        "eligibility_summary_hi": "18 से 40 वर्ष की आयु का भारतीय नागरिक जिसके पास बचत बैंक खाता हो, और जो आयकर दाता न हो।",
        "exclusion_summary": [
            "Citizens who are or have been income tax payers (effective October 1, 2022).",
            "Individuals below 18 years or above 40 years of age.",
        ],
        "application_process": [
            "Visit the bank or post office branch where you hold your savings account (or use netbanking/mobile banking).",
            "Fill out the Atal Pension Yojana (APY) Registration Form.",
            "Select your desired monthly pension slab (₹1,000 to ₹5,000) and contribution frequency.",
            "Provide Aadhaar and mobile number for auto-debit mandate and PRAN generation.",
        ],
        "important_dates": "Ongoing year-round enrollment",
        "official_url": "https://npscra.nsdl.co.in/scheme-details.php",
        "is_featured": False,
        "rule_source": "https://npscra.nsdl.co.in & PFRDA Statutory Notification (Oct 2022)",
        "verification_status": "VERIFIED",
        "rule_definition": {
            "inclusion": {
                "logic": "AND",
                "conditions": [
                    {
                        "field": "age",
                        "operator": "between",
                        "value": [18, 40],
                        "description": "Applicant age is between 18 and 40 years",
                        "description_hi": "आवेदक की आयु 18 से 40 वर्ष के बीच है",
                        "missing_prompt": "Provide your age to check the 18–40 years entry window",
                        "missing_prompt_hi": "18-40 वर्ष की आयु सीमा जांचने के लिए अपनी आयु दर्ज करें",
                    },
                    {
                        "field": "has_bank_account",
                        "operator": "eq",
                        "value": True,
                        "description": "Holds an active savings bank or post office account",
                        "description_hi": "सक्रिय बचत बैंक या डाकघर खाता है",
                        "missing_prompt": "Confirm whether you have a savings bank/post office account",
                        "missing_prompt_hi": "पुष्टि करें कि आपके पास बचत बैंक या डाकघर खाता है या नहीं",
                    },
                ],
            },
            "exclusion": [
                {
                    "field": "is_income_tax_payer",
                    "operator": "eq",
                    "value": True,
                    "description": "Excluded: Income tax payers are not eligible to join APY (effective Oct 1, 2022)",
                    "description_hi": "अपवर्जित: आयकर दाता एपीवाई में शामिल होने के पात्र नहीं हैं (1 अक्टूबर 2022 से प्रभावी)",
                    "missing_prompt": "Confirm whether you are or have been an income tax payer",
                    "missing_prompt_hi": "पुष्टि करें कि आप आयकर दाता हैं या रह चुके हैं",
                    "not_excluded_label": "Not an income tax payer",
                    "not_excluded_label_hi": "आयकर दाता नहीं हैं",
                }
            ],
        },
        "documents": [
            ("Aadhaar Card", "आधार कार्ड", "Primary KYC document for APY enrollment.", True, None),
            ("Savings Bank / Post Office Account Details", "बचत बैंक / डाकघर खाता विवरण", "Required for auto-debit of monthly/quarterly/half-yearly contribution.", True, None),
            ("Mobile Number", "मोबाइल नंबर", "For PRAN confirmation and periodic SMS alerts.", True, None),
        ],
    },
    {
        "id": "PM_SVANIDHI",
        "name": "PM Street Vendor's AtmaNirbhar Nidhi (PM SVANidhi)",
        "name_hi": "पीएम स्ट्रीट वेंडर्स आत्मनिर्भर निधि (पीएम स्वनिधि)",
        "short_description": "Collateral-free working capital micro-loans (₹15,000 to ₹50,000) with 7% interest subsidy for urban street vendors.",
        "short_description_hi": "शहरी रेहड़ी-पटरी विक्रेताओं के लिए 7% ब्याज सब्सिडी के साथ ₹15,000 से ₹50,000 तक का बिना गारंटी कार्यशील पूंजी ऋण।",
        "description": (
            "PM SVANidhi is a special micro-credit facility by the Ministry of Housing and Urban Affairs empowering "
            "street vendors in urban and peri-urban areas to resume and grow their livelihoods with progressive collateral-free "
            "working capital loans, 7% annual interest subsidy, and digital UPI cashback incentives."
        ),
        "description_hi": (
            "पीएम स्वनिधि आवासन और शहरी कार्य मंत्रालय की एक विशेष सूक्ष्म-ऋण सुविधा है जो शहरी और आस-पास के क्षेत्रों के "
            "रेहड़ी-पटरी विक्रेताओं को बिना गारंटी कार्यशील पूंजी ऋण, 7% वार्षिक ब्याज सब्सिडी और डिजिटल यूपीआई कैशबैक प्रदान करती है।"
        ),
        "department": "Ministry of Housing and Urban Affairs (MoHUA)",
        "government_level": "Central",
        "state_name": "All India",
        "category": "Urban Livelihood",
        "benefit_type": "Working Capital Loan",
        "target_beneficiaries": "Urban & Peri-Urban Street Vendors",
        "benefits": "Progressive collateral-free loans: 1st tranche up to ₹15,000, 2nd up to ₹25,000, 3rd up to ₹50,000; 7% interest subsidy; up to ₹100/month digital cashback.",
        "benefits_hi": "बिना गारंटी के क्रमिक ऋण: पहली किस्त ₹15,000 तक, दूसरी ₹25,000 तक, तीसरी ₹50,000 तक; 7% ब्याज सब्सिडी; ₹100/माह तक डिजिटल कैशबैक।",
        "eligibility_summary": "Street vendors operating in urban/peri-urban ULB limits possessing a Certificate of Vending (CoV), ULB ID card, or Letter of Recommendation (LoR).",
        "eligibility_summary_hi": "शहरी/अर्ध-शहरी ULB सीमा में कार्यरत रेहड़ी-पटरी विक्रेता जिनके पास CoV, ULB पहचान पत्र या अनुशंसा पत्र (LoR) हो।",
        "exclusion_summary": [
            "Non-vending occupations or vendors outside ULB jurisdiction without an LoR.",
        ],
        "application_process": [
            "Check vendor survey status or apply for a Letter of Recommendation (LoR) via pmsvanidhi.mohua.gov.in.",
            "Register using your mobile number and select your loan category (Surveyed / Unsurveyed / Left-Out).",
            "Complete Aadhaar e-KYC and upload your CoV/ID Card/LoR.",
            "Choose your preferred lending bank/MFI/NBFC and submit the application online or at a CSC.",
        ],
        "important_dates": "Ongoing loan applications on pmsvanidhi.mohua.gov.in",
        "official_url": "https://pmsvanidhi.mohua.gov.in",
        "is_featured": False,
        "rule_source": "https://pmsvanidhi.mohua.gov.in (MoHUA Official Guidelines)",
        "verification_status": "VERIFIED",
        "rule_definition": {
            "inclusion": {
                "logic": "AND",
                "conditions": [
                    {
                        "logic": "OR",
                        "description": "Engaged as a street vendor",
                        "description_hi": "रेहड़ी-पटरी विक्रेता के रूप में कार्यरत",
                        "conditions": [
                            {
                                "field": "is_street_vendor",
                                "operator": "eq",
                                "value": True,
                                "description": "Applicant is an active street vendor",
                                "description_hi": "आवेदक एक सक्रिय रेहड़ी-पटरी विक्रेता है",
                            },
                            {
                                "field": "occupation",
                                "operator": "eq",
                                "value": "street_vendor",
                                "description": "Occupation is street vendor / hawker",
                                "description_hi": "व्यवसाय रेहड़ी-पटरी विक्रेता है",
                            },
                        ],
                    },
                    {
                        "field": "urban_or_rural",
                        "operator": "eq",
                        "value": "urban",
                        "description": "Vending within Urban Local Body (ULB) / peri-urban limits",
                        "description_hi": "शहरी स्थानीय निकाय (ULB) सीमा के भीतर व्यापार",
                        "missing_prompt": "Confirm whether you vend within an Urban Local Body (urban area)",
                        "missing_prompt_hi": "पुष्टि करें कि आप शहरी स्थानीय निकाय (शहरी क्षेत्र) में व्यापार करते हैं",
                    },
                    {
                        "field": "has_vending_certificate",
                        "operator": "eq",
                        "value": True,
                        "description": "Holds Certificate of Vending (CoV), ULB ID Card, or Letter of Recommendation (LoR)",
                        "description_hi": "वेंडिंग प्रमाणपत्र (CoV), ULB आईडी कार्ड या अनुशंसा पत्र (LoR) उपलब्ध है",
                        "missing_prompt": "Confirm whether you have a Certificate of Vending (CoV) or Letter of Recommendation (LoR)",
                        "missing_prompt_hi": "पुष्टि करें कि आपके पास वेंडिंग प्रमाणपत्र (CoV) या अनुशंसा पत्र (LoR) है या नहीं",
                    },
                ],
            },
            "exclusion": [],
        },
        "documents": [
            ("Identity & Address Proof (Aadhaar / Voter ID / PAN)", "पहचान और पता प्रमाण (आधार / वोटर आईडी / पैन)", "Any valid government KYC document.", True, None),
            ("Certificate of Vending (CoV) / ULB ID Card", "वेंडिंग प्रमाणपत्र (CoV) / ULB पहचान पत्र", "Issued by Urban Local Body (or Letter of Recommendation from ULB/TVC if unsurveyed).", True, None),
            ("Savings Bank Account Details", "बचत बैंक खाता विवरण", "Active bank account for loan disbursal and DBT interest subsidy.", True, None),
            ("Previous Tranche Loan Closure Proof", "पिछले ऋण समापन का प्रमाण", "Proof of timely repayment of 1st/2nd loan.", False, "Required for 2nd and 3rd loan tranches only"),
        ],
    },
]


def _load_external_catalog() -> List[Dict[str, Any]]:
    """Load the expanded Central and State government scheme catalog JSON if present."""
    catalog_path = Path(__file__).resolve().parents[2] / "data" / "schemes_catalog.json"
    if not catalog_path.exists():
        return []
    try:
        items = json.loads(catalog_path.read_text(encoding="utf-8"))
        return items if isinstance(items, list) else []
    except Exception:
        return []


_EXISTING_IDS = {item["id"] for item in SCHEMES_SEED}
for _extra_scheme in _load_external_catalog():
    if isinstance(_extra_scheme, dict) and _extra_scheme.get("id") and _extra_scheme["id"] not in _EXISTING_IDS:
        SCHEMES_SEED.append(_extra_scheme)
        _EXISTING_IDS.add(_extra_scheme["id"])


def seed_database(db: Session) -> None:
    """Idempotently populate verified schemes, rules, documents, and a demo citizen user."""
    for item in SCHEMES_SEED:
        existing = db.query(Scheme).filter(Scheme.id == item["id"]).first()
        if not existing:
            scheme = Scheme(
                id=item["id"],
                name=item["name"],
                name_hi=item["name_hi"],
                short_description=item["short_description"],
                short_description_hi=item["short_description_hi"],
                description=item["description"],
                description_hi=item["description_hi"],
                department=item["department"],
                government_level=item["government_level"],
                state_name=item["state_name"],
                category=item["category"],
                benefit_type=item["benefit_type"],
                target_beneficiaries=item["target_beneficiaries"],
                benefits=item["benefits"],
                benefits_hi=item["benefits_hi"],
                eligibility_summary=item["eligibility_summary"],
                eligibility_summary_hi=item["eligibility_summary_hi"],
                exclusion_summary=item["exclusion_summary"],
                application_process=item["application_process"],
                important_dates=item["important_dates"],
                official_url=item["official_url"],
                status="active",
                is_featured=item["is_featured"],
                last_verified_at=VERIFIED_AT,
            )
            db.add(scheme)
            db.flush()

            rule = EligibilityRule(
                scheme_id=item["id"],
                rule_definition=item["rule_definition"],
                rule_source=item["rule_source"],
                verification_status=item["verification_status"],
                last_verified_at=VERIFIED_AT,
            )
            db.add(rule)

            for doc_name, doc_name_hi, doc_desc, is_mandatory, condition_note in item["documents"]:
                db.add(
                    RequiredDocument(
                        scheme_id=item["id"],
                        document_name=doc_name,
                        document_name_hi=doc_name_hi,
                        description=doc_desc,
                        is_mandatory=is_mandatory,
                        condition_note=condition_note,
                    )
                )
        elif existing.id in ("PM_KISAN", "PM_JAY", "PMAY_GRAMIN", "AGRI_INFRA_FUND", "DDU_GKY", "PM_KUSUM") and existing.eligibility_rule:
            existing.eligibility_rule.rule_definition = item["rule_definition"]
            existing.eligibility_rule.rule_source = item["rule_source"]
            existing.eligibility_rule.verification_status = item["verification_status"]

    # Create a non-privileged demo citizen account for quick evaluation if missing
    demo_email = "demo@policylens.in"
    if not db.query(User).filter(User.email == demo_email).first():
        demo_user = User(
            name="Aarav Sharma",
            email=demo_email,
            hashed_password=hash_password("DemoPass@123"),
            preferred_language="en",
            role="citizen",
        )
        db.add(demo_user)
        db.flush()
        db.add(
            UserProfile(
                user_id=demo_user.id,
                age=32,
                annual_income=180000,
                state="Uttar Pradesh",
                district="Lucknow",
                occupation="farmer",
                employment_status="self_employed",
                education="12th_pass",
                gender="male",
                social_category="OBC",
                disability_status=False,
                marital_status="married",
                land_ownership=True,
                is_income_tax_payer=False,
                owns_pucca_house=False,
                extra_attributes={
                    "urban_or_rural": "rural",
                    "has_bank_account": True,
                    "is_govt_employee": False,
                    "monthly_pension": 0,
                },
            )
        )

    db.commit()


def export_knowledge_base_files(target_dir: Path) -> List[Dict[str, str]]:
    """Generate structured bilingual knowledge-base text files from verified seed data."""
    target_dir.mkdir(parents=True, exist_ok=True)
    exported: List[Dict[str, str]] = []
    for item in SCHEMES_SEED:
        filename = f"{item['id']}.txt"
        file_path = target_dir / filename
        doc_lines = [
            f"Scheme ID: {item['id']}",
            f"Scheme Name (English): {item['name']}",
            f"Scheme Name (Hindi): {item['name_hi']}",
            f"Department: {item['department']}",
            f"Government Level: {item['government_level']} ({item['state_name']})",
            f"Category: {item['category']} | Benefit Type: {item['benefit_type']}",
            f"Official Portal URL: {item['official_url']}",
            f"Verification Source: {item['rule_source']}",
            f"Last Verified Date: {VERIFIED_AT.strftime('%Y-%m-%d')}",
            "",
            "Overview (English):",
            item["description"],
            "",
            "Overview (Hindi):",
            item["description_hi"],
            "",
            "Benefits (English):",
            item["benefits"],
            "",
            "Benefits (Hindi):",
            item["benefits_hi"],
            "",
            "Eligibility Summary (English):",
            item["eligibility_summary"],
            "",
            "Eligibility Summary (Hindi):",
            item["eligibility_summary_hi"],
            "",
            "[ELIGIBILITY_CRITERIA]",
            *[
                f"- {c.get('description')}"
                for c in (item.get("rule_definition", {}).get("inclusion", {}).get("conditions") or [])
                if isinstance(c, dict) and c.get("description")
            ],
            "",
            "Exclusion Criteria:",
            *[f"- {ex}" for ex in item["exclusion_summary"]],
            "",
            "Required Documents:",
            *[
                f"- {d[0]} ({d[1]}): {d[2]} [{'Mandatory' if d[3] else 'Conditional'}]"
                + (f" Note: {d[4]}" if d[4] else "")
                for d in item["documents"]
            ],
            "",
            "[APPLICATION_INSTRUCTIONS]",
            "Application Procedure:",
            *[f"{idx + 1}. {step}" for idx, step in enumerate(item["application_process"])],
            "",
            f"Important Dates: {item['important_dates']}",
        ]
        file_path.write_text("\n".join(doc_lines), encoding="utf-8")
        exported.append(
            {
                "scheme_id": item["id"],
                "document_name": f"{item['name']} Official Reference",
                "source_url": item["official_url"],
                "file_path": str(file_path),
                "language": "bi",
            }
        )
    return exported
