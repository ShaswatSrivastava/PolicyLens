import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  CheckSquare,
  ExternalLink,
  Globe,
  HelpCircle,
  RotateCcw,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { checklistsApi, eligibilityApi } from "@/services/api";
import { useLanguage } from "@/context/LanguageContext";
import { useAuth } from "@/context/AuthContext";
import { LanguageSelector } from "@/components/LanguageSelector";
import { INDIAN_STATES_AND_UTS, SCHEME_CATEGORIES } from "@/constants/india";
import type { EligibilityCheckResponse, Language, SchemeEligibilityResult } from "@/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Input, Select } from "@/components/ui/Input";
import { Progress } from "@/components/ui/Progress";

interface FormState {
  age: string;
  annual_income: string;
  state: string;
  district: string;
  urban_or_rural: string;
  occupation: string;
  employment_status: string;
  education: string;
  gender: string;
  social_category: string;
  disability_status: string;
  marital_status: string;
  land_ownership: string;
  owns_pucca_house: string;
  is_income_tax_payer: string;
  has_bank_account: string;
  is_govt_employee: string;
  is_bpl_or_secc: string;
  has_girl_child_under_10: string;
  is_enrolled_fulltime_degree: string;
  class12_above_80_percentile: string;
  availing_other_scholarship: string;
  has_vending_certificate: string;
}

const INITIAL_FORM: FormState = {
  age: "",
  annual_income: "",
  state: "Uttar Pradesh",
  district: "",
  urban_or_rural: "",
  occupation: "",
  employment_status: "",
  education: "",
  gender: "",
  social_category: "",
  disability_status: "",
  marital_status: "",
  land_ownership: "",
  owns_pucca_house: "",
  is_income_tax_payer: "",
  has_bank_account: "",
  is_govt_employee: "",
  is_bpl_or_secc: "",
  has_girl_child_under_10: "",
  is_enrolled_fulltime_degree: "",
  class12_above_80_percentile: "",
  availing_other_scholarship: "",
  has_vending_certificate: "",
};

const INDIAN_STATES = [...INDIAN_STATES_AND_UTS, "Other State / UT"];

function parseBoolSelect(val: string): boolean | null {
  if (val === "yes") return true;
  if (val === "no") return false;
  return null;
}

function boolToSelect(val: unknown): string {
  if (val === true) return "yes";
  if (val === false) return "no";
  return "";
}

export function EligibilityCheckerPage() {
  const { user } = useAuth();
  const { language, setLanguage, t } = useLanguage();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const targetScheme = searchParams.get("scheme");

  const [step, setStep] = useState(1);
  const [form, setForm] = useState<FormState>(INITIAL_FORM);
  const [categoryFilter, setCategoryFilter] = useState("All");
  const [includeAllStates, setIncludeAllStates] = useState(false);
  const [prefilled, setPrefilled] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [apiError, setApiError] = useState<string | null>(null);
  const [results, setResults] = useState<EligibilityCheckResponse | null>(null);

  useEffect(() => {
    if (user?.profile && !prefilled) {
      const p = user.profile;
      const extra = (p.extra_attributes || {}) as Record<string, unknown>;
      setForm({
        age: p.age !== null && p.age !== undefined ? String(p.age) : "",
        annual_income:
          p.annual_income !== null && p.annual_income !== undefined
            ? String(p.annual_income)
            : "",
        state: p.state || "Uttar Pradesh",
        district: p.district || "",
        urban_or_rural: (extra.urban_or_rural as string) || "",
        occupation: p.occupation || "",
        employment_status: p.employment_status || "",
        education: p.education || "",
        gender: p.gender || "",
        social_category: p.social_category || "",
        disability_status: boolToSelect(p.disability_status),
        marital_status: p.marital_status || "",
        land_ownership: boolToSelect(p.land_ownership),
        owns_pucca_house: boolToSelect(p.owns_pucca_house),
        is_income_tax_payer: boolToSelect(p.is_income_tax_payer),
        has_bank_account: boolToSelect(extra.has_bank_account),
        is_govt_employee: boolToSelect(extra.is_govt_employee),
        is_bpl_or_secc: boolToSelect(extra.is_bpl_or_secc),
        has_girl_child_under_10: boolToSelect(extra.has_girl_child_under_10),
        is_enrolled_fulltime_degree: boolToSelect(extra.is_enrolled_fulltime_degree),
        class12_above_80_percentile: boolToSelect(extra.class12_above_80_percentile),
        availing_other_scholarship: boolToSelect(extra.availing_other_scholarship),
        has_vending_certificate: boolToSelect(extra.has_vending_certificate),
      });
      setPrefilled(true);
    }
  }, [user, prefilled]);

  const updateField = (key: keyof FormState, value: string) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    if (errors[key]) {
      setErrors((prev) => {
        const copy = { ...prev };
        delete copy[key];
        return copy;
      });
    }
  };

  const validateStep = (currentStep: number): boolean => {
    const newErrors: Record<string, string> = {};
    if (currentStep === 1) {
      if (form.age !== "") {
        const ageNum = Number(form.age);
        if (Number.isNaN(ageNum) || ageNum < 0 || ageNum > 120) {
          newErrors.age = t("Enter a valid age (0–120)", "मान्य आयु दर्ज करें (0–120)");
        }
      }
    }
    if (currentStep === 2) {
      if (form.annual_income !== "") {
        const incNum = Number(form.annual_income);
        if (Number.isNaN(incNum) || incNum < 0) {
          newErrors.annual_income = t(
            "Income cannot be negative",
            "आय नकारात्मक नहीं हो सकती"
          );
        }
      }
      if (!form.state) {
        newErrors.state = t("Please select your state", "कृपया अपना राज्य चुनें");
      }
    }
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleNext = () => {
    if (validateStep(step)) {
      setStep((s) => Math.min(4, s + 1));
    }
  };

  const handleSubmit = async () => {
    if (!validateStep(step)) return;
    setSubmitting(true);
    setApiError(null);

    const profilePayload: Record<string, unknown> = {
      age: form.age !== "" ? Number(form.age) : null,
      annual_income: form.annual_income !== "" ? Number(form.annual_income) : null,
      state: form.state || null,
      district: form.district.trim() || null,
      urban_or_rural: form.urban_or_rural || null,
      occupation: form.occupation || null,
      employment_status: form.employment_status || null,
      education: form.education || null,
      gender: form.gender || null,
      social_category: form.social_category || null,
      disability_status: parseBoolSelect(form.disability_status),
      marital_status: form.marital_status || null,
      land_ownership: parseBoolSelect(form.land_ownership),
      owns_pucca_house: parseBoolSelect(form.owns_pucca_house),
      is_income_tax_payer: parseBoolSelect(form.is_income_tax_payer),
      has_bank_account: parseBoolSelect(form.has_bank_account),
      is_govt_employee: parseBoolSelect(form.is_govt_employee),
      is_bpl_or_secc: parseBoolSelect(form.is_bpl_or_secc),
      has_girl_child_under_10: parseBoolSelect(form.has_girl_child_under_10),
      is_street_vendor: form.occupation === "street_vendor" ? true : null,
      has_vending_certificate: parseBoolSelect(form.has_vending_certificate),
      is_enrolled_fulltime_degree: parseBoolSelect(form.is_enrolled_fulltime_degree),
      class12_above_80_percentile: parseBoolSelect(form.class12_above_80_percentile),
      availing_other_scholarship: parseBoolSelect(form.availing_other_scholarship),
    };

    try {
      const res = await eligibilityApi.check({
        profile: profilePayload,
        language,
        scheme_ids: targetScheme ? [targetScheme] : undefined,
        state_filter:
          !includeAllStates && form.state && form.state !== "Other State / UT"
            ? form.state
            : undefined,
        category_filter: categoryFilter !== "All" ? categoryFilter : undefined,
        include_ai_explanation: true,
        save_to_profile: true,
      });
      setResults(res);
    } catch (err: any) {
      setApiError(
        err?.response?.data?.detail ||
          "Could not evaluate eligibility right now. Please try again."
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleCreateChecklist = async (schemeId: string) => {
    if (!user) {
      navigate("/login", { state: { from: { pathname: "/eligibility" } } });
      return;
    }
    await checklistsApi.create(schemeId);
    navigate("/checklists");
  };

  const isFarmer = form.occupation === "farmer" || form.urban_or_rural === "rural";
  const isStudent =
    form.occupation === "student" ||
    ["12th_pass", "undergraduate", "postgraduate"].includes(form.education);
  const isVendor = form.occupation === "street_vendor";

  if (results) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <Badge variant="emerald" className="mb-2">
              <ShieldCheck className="h-3.5 w-3.5" />
              {t("Deterministic Rule Engine Report", "निश्चित नियम इंजन रिपोर्ट")}
            </Badge>
          <h1 className="text-3xl font-bold tracking-tight text-[#1E242B]">
            {t("Your Eligibility Results", "आपकी पात्रता के परिणाम")}
          </h1>
          <p className="mt-1 text-sm text-[#4A5568]">
              {t(
                `Evaluated ${results.total_evaluated} verified schemes against your profile.`,
                `आपकी प्रोफ़ाइल के आधार पर ${results.total_evaluated} सत्यापित योजनाओं की जांच की गई।`
              )}
            </p>
          </div>
          <div className="flex gap-2.5">
            <Button
              variant="secondary"
              onClick={() => {
                setResults(null);
                setStep(1);
              }}
            >
              <RotateCcw className="h-4 w-4" />
              {t("Edit Answers", "उत्तर बदलें")}
            </Button>
          </div>
        </div>

        {/* Summary Counters */}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card className="border-emerald-200 bg-emerald-50/40">
            <CardContent className="p-5">
              <div className="text-xs font-semibold uppercase text-emerald-700">
                {t("Eligible", "पात्र")}
              </div>
              <div className="mt-1 text-3xl font-bold text-emerald-900">
                {results.eligible.length}
              </div>
            </CardContent>
          </Card>
          <Card className="border-amber-200 bg-amber-50/40">
            <CardContent className="p-5">
              <div className="text-xs font-semibold uppercase text-amber-800">
                {t("Potentially Eligible", "संभावित पात्र")}
              </div>
              <div className="mt-1 text-3xl font-bold text-amber-950">
                {results.potentially_eligible.length}
              </div>
            </CardContent>
          </Card>
          <Card className="border-blue-200 bg-blue-50/40">
            <CardContent className="p-5">
              <div className="text-xs font-semibold uppercase text-blue-800">
                {t("Needs Verification", "सत्यापन आवश्यक")}
              </div>
              <div className="mt-1 text-3xl font-bold text-blue-950">
                {(results.needs_verification || []).length}
              </div>
            </CardContent>
          </Card>
          <Card className="border-slate-200 bg-slate-50/70">
            <CardContent className="p-5">
              <div className="text-xs font-semibold uppercase text-slate-600">
                {t("Not Eligible", "पात्र नहीं")}
              </div>
              <div className="mt-1 text-3xl font-bold text-slate-900">
                {results.not_eligible.length}
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Eligible Schemes */}
        <ResultSection
          title={t("1. Eligible Schemes", "1. पात्र योजनाएं")}
          subtitle={t(
            "You satisfy all evaluated conditions and triggered no exclusions.",
            "आप सभी जांची गई शर्तों को पूरा करते हैं और कोई अपवर्जन लागू नहीं होता।"
          )}
          items={results.eligible}
          language={language}
          onChecklist={handleCreateChecklist}
          t={t}
        />

        {/* Potentially Eligible */}
        <ResultSection
          title={t(
            "2. Potentially Eligible / More Information Required",
            "2. संभावित पात्र / अतिरिक्त जानकारी आवश्यक"
          )}
          subtitle={t(
            "Missing details are never treated as failure—provide the highlighted details on the official portal or edit answers.",
            "अधूरी जानकारी को अयोग्यता नहीं माना जाता—आवश्यक विवरण की पुष्टि करें।"
          )}
          items={results.potentially_eligible}
          language={language}
          onChecklist={handleCreateChecklist}
          t={t}
        />

        {/* Needs Official Verification */}
        <ResultSection
          title={t(
            "3. Needs Official Government Verification",
            "3. आधिकारिक सरकारी सत्यापन आवश्यक"
          )}
          subtitle={t(
            "Eligibility requires checking an official government beneficiary database, survey list (Awaas+ / SECC), or Aadhaar eKYC.",
            "पात्रता के लिए सरकारी लाभार्थी डेटाबेस, सर्वेक्षण सूची या आधार eKYC सत्यापन आवश्यक है।"
          )}
          items={results.needs_verification || []}
          language={language}
          onChecklist={handleCreateChecklist}
          t={t}
        />

        {/* Not Eligible */}
        <ResultSection
          title={t("4. Not Eligible", "4. अपात्र योजनाएं")}
          subtitle={t(
            "One or more mandatory criteria or exclusion rules were not met.",
            "एक या अधिक अनिवार्य मानदंड या अपवर्जन नियम पूरे नहीं हुए।"
          )}
          items={results.not_eligible}
          language={language}
          onChecklist={handleCreateChecklist}
          t={t}
        />
      </div>
    );
  }

  const progressPct = (step / 4) * 100;

  return (
    <div className="mx-auto max-w-3xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#1E242B]">
            {t("Eligibility Checker", "पात्रता जांच फॉर्म")}
          </h1>
          <p className="mt-1 text-sm text-[#4A5568]">
            {t(
              "Leave any field blank if unknown—missing information never automatically disqualifies you.",
              "यदि कोई जानकारी पता न हो तो खाली छोड़ दें—अधूरी जानकारी से आप स्वतः अपात्र नहीं होते।"
            )}
          </p>
        </div>
        <LanguageSelector />
      </div>

      {/* Step Indicator */}
      <div className="mb-6">
        <div className="flex items-center justify-between text-xs font-medium text-[#4A5568] mb-2">
          <span>
            {t(`Step ${step} of 4`, `चरण ${step} / 4`)}
          </span>
          <span>{Math.round(progressPct)}%</span>
        </div>
        <Progress value={progressPct} />
      </div>

      {targetScheme && (
        <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between rounded-xl border border-[#F6D5BE] bg-[#FFF3EA] px-4 py-3 text-xs text-[#1E242B]">
          <span>
            {t(
              `Evaluating specifically for scheme: ${targetScheme}`,
              `केवल योजना ${targetScheme} के लिए पात्रता जांच हो रही है`
            )}
          </span>
          <button
            type="button"
            onClick={() => setSearchParams({})}
            className="font-semibold text-blue-700 hover:underline self-start sm:self-auto"
          >
            {t("Check all schemes instead", "सभी योजनाएं जांचें")}
          </button>
        </div>
      )}

      {apiError && (
        <div className="mb-4 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{apiError}</span>
        </div>
      )}

      <Card>
        <CardContent className="p-6 sm:p-8 space-y-6">
          {step === 1 && (
            <div className="space-y-5">
              <h2 className="text-lg font-semibold text-slate-900">
                {t("Step 1: Basic Demographics", "चरण 1: बुनियादी जानकारी")}
              </h2>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("Age (years)", "आयु (वर्ष)")}
                  </label>
                  <Input
                    type="number"
                    min={0}
                    max={120}
                    placeholder="e.g. 28"
                    value={form.age}
                    onChange={(e) => updateField("age", e.target.value)}
                  />
                  {errors.age && (
                    <p className="mt-1 text-xs text-rose-600">{errors.age}</p>
                  )}
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("Gender (optional, scheme-relevant)", "लिंग (वैकल्पिक)")}
                  </label>
                  <Select
                    value={form.gender}
                    onChange={(e) => updateField("gender", e.target.value)}
                  >
                    <option value="">{t("Prefer not to say / Select", "चुनें")}</option>
                    <option value="male">{t("Male", "पुरुष")}</option>
                    <option value="female">{t("Female", "महिला")}</option>
                    <option value="other">{t("Other", "अन्य")}</option>
                  </Select>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("Marital Status (optional)", "वैवाहिक स्थिति (वैकल्पिक)")}
                  </label>
                  <Select
                    value={form.marital_status}
                    onChange={(e) => updateField("marital_status", e.target.value)}
                  >
                    <option value="">{t("Select", "चुनें")}</option>
                    <option value="single">{t("Single / Unmarried", "अविवाहित")}</option>
                    <option value="married">{t("Married", "विवाहित")}</option>
                    <option value="widowed">{t("Widowed", "विधवा/विधुर")}</option>
                  </Select>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("Do you have a girl child below 10 years?", "क्या आपकी 10 वर्ष से कम आयु की बालिका है?")}
                  </label>
                  <Select
                    value={form.has_girl_child_under_10}
                    onChange={(e) => updateField("has_girl_child_under_10", e.target.value)}
                  >
                    <option value="">{t("Not sure / Skip", "छोड़ें")}</option>
                    <option value="yes">{t("Yes", "हाँ")}</option>
                    <option value="no">{t("No", "नहीं")}</option>
                  </Select>
                </div>
              </div>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-5">
              <h2 className="text-lg font-semibold text-slate-900">
                {t("Step 2: Income & Location", "चरण 2: आय और निवास स्थान")}
              </h2>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("Annual Family Income (INR ₹)", "वार्षिक पारिवारिक आय (₹ में)")}
                  </label>
                  <Input
                    type="number"
                    min={0}
                    placeholder="e.g. 200000"
                    value={form.annual_income}
                    onChange={(e) => updateField("annual_income", e.target.value)}
                  />
                  {errors.annual_income && (
                    <p className="mt-1 text-xs text-rose-600">{errors.annual_income}</p>
                  )}
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("Area Type", "क्षेत्र का प्रकार")}
                  </label>
                  <Select
                    value={form.urban_or_rural}
                    onChange={(e) => updateField("urban_or_rural", e.target.value)}
                  >
                    <option value="">{t("Select Urban or Rural", "शहरी या ग्रामीण चुनें")}</option>
                    <option value="urban">{t("Urban (City / Town)", "शहरी")}</option>
                    <option value="rural">{t("Rural (Village)", "ग्रामीण")}</option>
                  </Select>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("State / UT", "राज्य / केंद्र शासित प्रदेश")}
                  </label>
                  <Select
                    value={form.state}
                    onChange={(e) => updateField("state", e.target.value)}
                  >
                    {INDIAN_STATES.map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </Select>
                  {errors.state && (
                    <p className="mt-1 text-xs text-rose-600">{errors.state}</p>
                  )}
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("District (optional)", "जिला (वैकल्पिक)")}
                  </label>
                  <Input
                    placeholder="e.g. Lucknow"
                    value={form.district}
                    onChange={(e) => updateField("district", e.target.value)}
                  />
                </div>
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="space-y-5">
              <h2 className="text-lg font-semibold text-slate-900">
                {t("Step 3: Occupation, Education & Category", "चरण 3: व्यवसाय, शिक्षा और श्रेणी")}
              </h2>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("Primary Occupation", "मुख्य व्यवसाय")}
                  </label>
                  <Select
                    value={form.occupation}
                    onChange={(e) => updateField("occupation", e.target.value)}
                  >
                    <option value="">{t("Select occupation", "व्यवसाय चुनें")}</option>
                    <option value="farmer">{t("Farmer / Cultivator", "किसान / खेती")}</option>
                    <option value="student">{t("Student", "छात्र / छात्रा")}</option>
                    <option value="street_vendor">{t("Street Vendor / Hawker", "रेहड़ी-पटरी विक्रेता")}</option>
                    <option value="daily_wage_laborer">{t("Daily Wage / Construction Worker", "दैनिक मजदूर / निर्माण श्रमिक")}</option>
                    <option value="domestic_worker">{t("Domestic Worker", "घरेलू कामगार")}</option>
                    <option value="driver">{t("Transport Worker / Driver", "ड्राइवर / परिवहन कर्मी")}</option>
                    <option value="salaried">{t("Salaried Private Employee", "निजी वेतनभोगी कर्मचारी")}</option>
                    <option value="self_employed">{t("Self-Employed / Small Business", "स्वरोजगार / छोटा व्यवसाय")}</option>
                    <option value="artisan">{t("Traditional Artisan / Craftsperson", "पारंपरिक कारीगर / शिल्पकार")}</option>
                    <option value="entrepreneur">{t("Business / Startup Founder", "व्यवसाय / स्टार्टअप संस्थापक")}</option>
                    <option value="doctor">{t("Registered Professional (Doctor/Engineer/Lawyer/CA)", "पंजीकृत पेशेवर (डॉक्टर/इंजीनियर/वकील/CA)")}</option>
                  </Select>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("Employment Status", "रोजगार की स्थिति")}
                  </label>
                  <Select
                    value={form.employment_status}
                    onChange={(e) => updateField("employment_status", e.target.value)}
                  >
                    <option value="">{t("Select", "चुनें")}</option>
                    <option value="self_employed">{t("Self-Employed", "स्वरोजगार")}</option>
                    <option value="salaried">{t("Salaried", "वेतनभोगी")}</option>
                    <option value="student">{t("Student", "छात्र")}</option>
                    <option value="unemployed">{t("Unemployed", "बेरोजगार")}</option>
                    <option value="retired">{t("Retired", "सेवानिवृत्त")}</option>
                  </Select>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("Education Level", "शैक्षणिक स्तर")}
                  </label>
                  <Select
                    value={form.education}
                    onChange={(e) => updateField("education", e.target.value)}
                  >
                    <option value="">{t("Select", "चुनें")}</option>
                    <option value="below_10th">{t("Below 10th", "10वीं से कम")}</option>
                    <option value="10th_pass">{t("10th Pass", "10वीं पास")}</option>
                    <option value="12th_pass">{t("12th Pass", "12वीं पास")}</option>
                    <option value="undergraduate">{t("Undergraduate (College)", "स्नातक (कॉलेज)")}</option>
                    <option value="postgraduate">{t("Postgraduate", "स्नातकोत्तर")}</option>
                  </Select>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("Social Category (optional, scheme-relevant)", "सामाजिक श्रेणी (वैकल्पिक)")}
                  </label>
                  <Select
                    value={form.social_category}
                    onChange={(e) => updateField("social_category", e.target.value)}
                  >
                    <option value="">{t("Prefer not to say / Skip", "छोड़ें")}</option>
                    <option value="General">General</option>
                    <option value="OBC">OBC</option>
                    <option value="SC">SC</option>
                    <option value="ST">ST</option>
                  </Select>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("Person with Disability (optional)", "दिव्यांग स्थिति (वैकल्पिक)")}
                  </label>
                  <Select
                    value={form.disability_status}
                    onChange={(e) => updateField("disability_status", e.target.value)}
                  >
                    <option value="">{t("Skip", "छोड़ें")}</option>
                    <option value="no">{t("No", "नहीं")}</option>
                    <option value="yes">{t("Yes", "हाँ")}</option>
                  </Select>
                </div>
              </div>
            </div>
          )}

          {step === 4 && (
            <div className="space-y-5">
              <div>
                <h2 className="text-lg font-semibold text-slate-900">
                  {t(
                    "Step 4: Conditional Verification Questions",
                    "चरण 4: योजना-आधारित अतिरिक्त प्रश्न"
                  )}
                </h2>
                <p className="mt-1 text-xs text-slate-500">
                  {t(
                    "Only questions relevant to your profile are highlighted.",
                    "केवल आपकी प्रोफ़ाइल से संबंधित प्रश्न दिखाए जा रहे हैं।"
                  )}
                </p>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                {isFarmer && (
                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-slate-700">
                      {t("Does your family own cultivable land?", "क्या आपके परिवार के पास कृषि योग्य भूमि है?")}
                    </label>
                    <Select
                      value={form.land_ownership}
                      onChange={(e) => updateField("land_ownership", e.target.value)}
                    >
                      <option value="">{t("Not sure / Skip", "छोड़ें")}</option>
                      <option value="yes">{t("Yes", "हाँ")}</option>
                      <option value="no">{t("No", "नहीं")}</option>
                    </Select>
                  </div>
                )}

                {isStudent && (
                  <>
                    <div>
                      <label className="mb-1.5 block text-xs font-medium text-slate-700">
                        {t("Enrolled in regular full-time degree course?", "क्या नियमित पूर्णकालिक डिग्री कोर्स में नामांकित हैं?")}
                      </label>
                      <Select
                        value={form.is_enrolled_fulltime_degree}
                        onChange={(e) =>
                          updateField("is_enrolled_fulltime_degree", e.target.value)
                        }
                      >
                        <option value="">{t("Not sure / Skip", "छोड़ें")}</option>
                        <option value="yes">{t("Yes", "हाँ")}</option>
                        <option value="no">{t("No", "नहीं")}</option>
                      </Select>
                    </div>
                    <div>
                      <label className="mb-1.5 block text-xs font-medium text-slate-700">
                        {t("Class 12 marks above 80th percentile?", "क्या कक्षा 12 में 80वें परसेंटाइल से ऊपर अंक हैं?")}
                      </label>
                      <Select
                        value={form.class12_above_80_percentile}
                        onChange={(e) =>
                          updateField("class12_above_80_percentile", e.target.value)
                        }
                      >
                        <option value="">{t("Not sure / Skip", "छोड़ें")}</option>
                        <option value="yes">{t("Yes", "हाँ")}</option>
                        <option value="no">{t("No", "नहीं")}</option>
                      </Select>
                    </div>
                    <div>
                      <label className="mb-1.5 block text-xs font-medium text-slate-700">
                        {t("Already receiving another scholarship?", "क्या कोई अन्य छात्रवृत्ति प्राप्त कर रहे हैं?")}
                      </label>
                      <Select
                        value={form.availing_other_scholarship}
                        onChange={(e) =>
                          updateField("availing_other_scholarship", e.target.value)
                        }
                      >
                        <option value="">{t("Not sure / Skip", "छोड़ें")}</option>
                        <option value="no">{t("No", "नहीं")}</option>
                        <option value="yes">{t("Yes", "हाँ")}</option>
                      </Select>
                    </div>
                  </>
                )}

                {isVendor && (
                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-slate-700">
                      {t("Have Certificate of Vending (CoV) or ULB LoR?", "क्या वेंडिंग प्रमाणपत्र (CoV) या अनुशंसा पत्र है?")}
                    </label>
                    <Select
                      value={form.has_vending_certificate}
                      onChange={(e) =>
                        updateField("has_vending_certificate", e.target.value)
                      }
                    >
                      <option value="">{t("Not sure / Skip", "छोड़ें")}</option>
                      <option value="yes">{t("Yes", "हाँ")}</option>
                      <option value="no">{t("No", "नहीं")}</option>
                    </Select>
                  </div>
                )}

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("Does your family already own a pucca house?", "क्या परिवार के पास पहले से पक्का मकान है?")}
                  </label>
                  <Select
                    value={form.owns_pucca_house}
                    onChange={(e) => updateField("owns_pucca_house", e.target.value)}
                  >
                    <option value="">{t("Not sure / Skip", "छोड़ें")}</option>
                    <option value="no">{t("No", "नहीं")}</option>
                    <option value="yes">{t("Yes", "हाँ")}</option>
                  </Select>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("Are you / family an Income Tax payer?", "क्या आप / परिवार आयकर दाता हैं?")}
                  </label>
                  <Select
                    value={form.is_income_tax_payer}
                    onChange={(e) => updateField("is_income_tax_payer", e.target.value)}
                  >
                    <option value="">{t("Not sure / Skip", "छोड़ें")}</option>
                    <option value="no">{t("No", "नहीं")}</option>
                    <option value="yes">{t("Yes", "हाँ")}</option>
                  </Select>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("Do you have an active savings bank account?", "क्या सक्रिय बचत बैंक खाता है?")}
                  </label>
                  <Select
                    value={form.has_bank_account}
                    onChange={(e) => updateField("has_bank_account", e.target.value)}
                  >
                    <option value="">{t("Not sure / Skip", "छोड़ें")}</option>
                    <option value="yes">{t("Yes", "हाँ")}</option>
                    <option value="no">{t("No", "नहीं")}</option>
                  </Select>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("Serving or retired Govt Officer (non-Group D)?", "क्या सेवारत या सेवानिवृत्त सरकारी अधिकारी हैं?")}
                  </label>
                  <Select
                    value={form.is_govt_employee}
                    onChange={(e) => updateField("is_govt_employee", e.target.value)}
                  >
                    <option value="">{t("Not sure / Skip", "छोड़ें")}</option>
                    <option value="no">{t("No", "नहीं")}</option>
                    <option value="yes">{t("Yes", "हाँ")}</option>
                  </Select>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("Listed in BPL / SECC 2011 / Priority Ration Card?", "क्या बीपीएल / SECC 2011 / राशन कार्ड में शामिल हैं?")}
                  </label>
                  <Select
                    value={form.is_bpl_or_secc}
                    onChange={(e) => updateField("is_bpl_or_secc", e.target.value)}
                  >
                    <option value="">{t("Not sure / Skip", "छोड़ें")}</option>
                    <option value="yes">{t("Yes", "हाँ")}</option>
                    <option value="no">{t("No", "नहीं")}</option>
                  </Select>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-slate-700">
                    {t("Focus Category (optional)", "लक्षित श्रेणी (वैकल्पिक)")}
                  </label>
                  <Select
                    value={categoryFilter}
                    onChange={(e) => setCategoryFilter(e.target.value)}
                  >
                    {SCHEME_CATEGORIES.map((c) => (
                      <option key={c} value={c}>
                        {c === "All" ? t("All Categories (Full Check)", "सभी श्रेणियां") : c}
                      </option>
                    ))}
                  </Select>
                </div>
              </div>

              <label className="flex items-center gap-2 rounded-xl border border-[#E5DFD5] bg-[#FAF8F5] px-3.5 py-2.5 text-xs text-[#4A5568]">
                <input
                  type="checkbox"
                  checked={includeAllStates}
                  onChange={(e) => setIncludeAllStates(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-[#E86F1F] focus:ring-[#E86F1F]"
                />
                <span>
                  {t(
                    "Include schemes exclusive to other Indian states in results (by default, checks Central All-India schemes + your selected state).",
                    "अन्य राज्यों की योजनाएं भी परिणाम में शामिल करें (डिफ़ॉल्ट रूप से केंद्रीय + आपके राज्य की योजनाएं जांची जाती हैं)।"
                  )}
                </span>
              </label>
            </div>
          )}

          {/* Navigation Buttons */}
          <div className="flex items-center justify-between border-t border-slate-100 pt-5">
            <Button
              type="button"
              variant="secondary"
              disabled={step === 1}
              onClick={() => setStep((s) => Math.max(1, s - 1))}
            >
              <ArrowLeft className="h-4 w-4" />
              {t("Back", "पीछे")}
            </Button>

            {step < 4 ? (
              <Button type="button" onClick={handleNext}>
                {t("Continue", "आगे बढ़ें")}
                <ArrowRight className="h-4 w-4" />
              </Button>
            ) : (
              <Button
                type="button"
                variant="accent"
                onClick={handleSubmit}
                disabled={submitting}
              >
                {submitting
                  ? t("Evaluating...", "जांच हो रही है...")
                  : t("Check Eligibility", "पात्रता जांचें")}
              </Button>
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

function ResultSection({
  title,
  subtitle,
  items,
  language,
  onChecklist,
  t,
}: {
  title: string;
  subtitle: string;
  items: SchemeEligibilityResult[];
  language: Language;
  onChecklist: (schemeId: string) => void;
  t: (en: string, hi: string) => string;
}) {
  if (items.length === 0) return null;

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-xl font-bold text-slate-900">{title}</h2>
        <p className="text-sm text-slate-600">{subtitle}</p>
      </div>
      <div className="space-y-4">
        {items.map((item) => {
          const badgeVariant =
            item.status === "ELIGIBLE"
              ? "emerald"
              : item.status === "NEEDS_VERIFICATION"
              ? "blue"
              : item.status === "POTENTIALLY_ELIGIBLE"
              ? "amber"
              : "rose";

          return (
            <Card key={item.scheme_id}>
              <CardContent className="p-6 space-y-4">
                <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2 mb-1.5">
                      <Badge variant={badgeVariant}>
                        {item.status.replace("_", " ")}
                      </Badge>
                      <Badge variant="neutral">{item.category}</Badge>
                    </div>
                    <h3 className="text-lg font-semibold text-slate-900">
                      {language === "hi" ? item.scheme_name_hi : item.scheme_name}
                    </h3>
                  </div>
                  <div className="flex flex-wrap gap-2 shrink-0">
                    {item.status !== "NOT_ELIGIBLE" && (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => onChecklist(item.scheme_id)}
                      >
                        <CheckSquare className="h-3.5 w-3.5" />
                        {t("Checklist", "चेकलिस्ट")}
                      </Button>
                    )}
                    <a href={item.official_url} target="_blank" rel="noreferrer">
                      <Button size="sm" variant="accent">
                        {t("Apply Portal", "आवेदन पोर्टल")}
                        <ExternalLink className="h-3.5 w-3.5" />
                      </Button>
                    </a>
                  </div>
                </div>

                <p className="text-sm leading-relaxed text-slate-700">
                  {item.explanation}
                </p>

                {item.ai_explanation && (
                  <div className="rounded-xl border border-blue-200/70 bg-blue-50/50 p-3.5 text-sm text-slate-800">
                    <span className="font-semibold text-blue-800">
                      {t("AI Explanation: ", "AI व्याख्या: ")}
                    </span>
                    {item.ai_explanation}
                  </div>
                )}

                <div className="grid grid-cols-1 gap-4 md:grid-cols-3 text-xs">
                  {item.conditions_passed.length > 0 && (
                    <div className="rounded-xl bg-emerald-50/60 border border-emerald-200/60 p-3.5">
                      <div className="font-semibold text-emerald-900 mb-1.5 flex items-center gap-1.5">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        {t("Conditions Satisfied", "पूर्ण शर्तें")}
                      </div>
                      <ul className="space-y-1 text-emerald-900/90 list-disc pl-4">
                        {item.conditions_passed.map((c, idx) => (
                          <li key={idx}>{c}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {(item.conditions_failed.length > 0 ||
                    item.exclusions_triggered.length > 0) && (
                    <div className="rounded-xl bg-rose-50/60 border border-rose-200/60 p-3.5">
                      <div className="font-semibold text-rose-900 mb-1.5 flex items-center gap-1.5">
                        <XCircle className="h-3.5 w-3.5" />
                        {t("Not Satisfied / Exclusions", "अपूर्ण शर्तें / अपवर्जन")}
                      </div>
                      <ul className="space-y-1 text-rose-900/90 list-disc pl-4">
                        {item.conditions_failed.map((c, idx) => (
                          <li key={`f-${idx}`}>{c}</li>
                        ))}
                        {item.exclusions_triggered.map((e, idx) => (
                          <li key={`e-${idx}`}>{e}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {item.missing_information.length > 0 && (
                    <div className="rounded-xl bg-amber-50/60 border border-amber-200/60 p-3.5">
                      <div className="font-semibold text-amber-900 mb-1.5 flex items-center gap-1.5">
                        <HelpCircle className="h-3.5 w-3.5" />
                        {t("Missing Information", "अतिरिक्त आवश्यक जानकारी")}
                      </div>
                      <ul className="space-y-1 text-amber-900/90 list-disc pl-4">
                        {item.missing_information.map((m, idx) => (
                          <li key={idx}>{m}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>

                {item.required_documents.length > 0 && (
                  <div className="border-t border-slate-100 pt-3 flex flex-wrap items-center gap-2 text-xs">
                    <span className="font-semibold text-slate-700">
                      {t("Documents:", "दस्तावेज़:")}
                    </span>
                    {item.required_documents.map((doc) => (
                      <Badge key={doc.id} variant="neutral">
                        {language === "hi" ? doc.document_name_hi : doc.document_name}
                      </Badge>
                    ))}
                  </div>
                )}

                <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500 pt-1">
                  <span>{item.disclaimer}</span>
                  <Link
                    to={`/schemes/${item.scheme_id}`}
                    className="font-medium text-blue-600 hover:underline"
                  >
                    {t("Full Scheme Details →", "पूरा विवरण देखें →")}
                  </Link>
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>
    </section>
  );
}
