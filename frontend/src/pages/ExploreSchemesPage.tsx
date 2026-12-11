import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  ArrowRight,
  Building2,
  CheckCircle2,
  Database,
  ExternalLink,
  Filter,
  Globe,
  Search,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import { schemesApi } from "@/services/api";
import { useLanguage } from "@/context/LanguageContext";
import { INDIAN_STATES_AND_UTS, SCHEME_CATEGORIES } from "@/constants/india";
import type { LiveGovResult, SchemeSummary } from "@/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Input, Select } from "@/components/ui/Input";
import { DocumentBadges, getCategoryVisual } from "@/components/SchemeCardVisuals";

const BENEFIT_TYPES = [
  "All",
  "Cash Transfer",
  "Monthly Cash Transfer",
  "Crop Insurance",
  "Health Insurance",
  "Housing Grant",
  "Housing Subsidy",
  "Scholarship",
  "Savings & Tax Benefit",
  "Monthly Pension",
  "Free Skill Training",
  "Collateral-Free Business Loan",
  "Working Capital Loan",
];

const OCCUPATIONS = [
  { value: "All", label: "All Occupations" },
  { value: "farmer", label: "Farmer / Agriculture" },
  { value: "student", label: "Student" },
  { value: "street_vendor", label: "Street Vendor" },
  { value: "artisan", label: "Artisan / Craftsperson" },
  { value: "business", label: "MSME / Entrepreneur" },
  { value: "senior_citizen", label: "Senior Citizen" },
];

export function ExploreSchemesPage() {
  const { language, t } = useLanguage();
  const [searchParams, setSearchParams] = useSearchParams();

  const [query, setQuery] = useState(searchParams.get("q") || "");
  const [category, setCategory] = useState(searchParams.get("category") || "All");
  const [govLevel, setGovLevel] = useState("All");
  const [stateFilter, setStateFilter] = useState("All India");
  const [occupation, setOccupation] = useState("All");
  const [benefitType, setBenefitType] = useState("All");
  const [schemes, setSchemes] = useState<SchemeSummary[]>([]);
  const [liveGovResults, setLiveGovResults] = useState<LiveGovResult[]>([]);
  const [savingUrl, setSavingUrl] = useState<string | null>(null);
  const [savedSchemeMap, setSavedSchemeMap] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchSchemes = async (searchText?: string, categoryOverride?: string) => {
    setLoading(true);
    setError(null);
    try {
      const effectiveQ = searchText !== undefined ? searchText : query;
      const effectiveCat = categoryOverride !== undefined ? categoryOverride : category;
      const res = await schemesApi.list({
        q: effectiveQ.trim() || undefined,
        category: effectiveCat !== "All" ? effectiveCat : undefined,
        government_level: govLevel !== "All" ? govLevel : undefined,
        state: stateFilter !== "All India" ? stateFilter : undefined,
        occupation: occupation !== "All" ? occupation : undefined,
        benefit_type: benefitType !== "All" ? benefitType : undefined,
        lang: language,
      });
      setSchemes(res.schemes);
      setLiveGovResults(res.live_gov_results || []);
    } catch {
      setSchemes([]);
      setLiveGovResults([]);
      setError(
        t(
          "Could not load schemes from the backend. Please verify the API server is running.",
          "बैकएंड से योजनाएं लोड नहीं हो सकीं। कृपया जांचें कि API सर्वर चल रहा है।"
        )
      );
    } finally {
      setLoading(false);
    }
  };

  const handleSaveOfficialResult = async (hit: LiveGovResult) => {
    setSavingUrl(hit.official_url);
    try {
      const saved = await schemesApi.saveOfficial({
        source_url: hit.official_url,
        raw_text: hit.raw_text_for_ingest || `${hit.title}\n${hit.snippet}`,
        category: category !== "All" ? category : "Social Security & Pensions",
        government_level: stateFilter !== "All India" ? "State" : "Central",
        state_name: stateFilter,
        language,
      });
      setSavedSchemeMap((prev) => ({ ...prev, [hit.official_url]: saved.scheme_id }));
      fetchSchemes();
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Could not save official scheme.");
    } finally {
      setSavingUrl(null);
    }
  };

  useEffect(() => {
    const paramQ = searchParams.get("q") || "";
    const paramCat = searchParams.get("category") || "All";
    setQuery(paramQ);
    if (searchParams.get("category")) {
      setCategory(paramCat);
    }
    fetchSchemes(paramQ, searchParams.get("category") ? paramCat : category);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams, category, govLevel, stateFilter, occupation, benefitType, language]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (query.trim()) {
      setSearchParams({ q: query.trim() });
    } else {
      setSearchParams({});
    }
  };

  const resetFilters = () => {
    setQuery("");
    setCategory("All");
    setGovLevel("All");
    setStateFilter("All India");
    setOccupation("All");
    setBenefitType("All");
    setSearchParams({});
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-[#1E242B]">
            {t("Explore Government Schemes", "सरकारी योजनाएं खोजें")}
          </h1>
          <p className="mt-2 text-sm text-[#4A5568]">
            {t(
              "Search by scheme name or natural language and filter verified Central & State benefits.",
              "योजना के नाम या सरल भाषा से खोजें और सत्यापित लाभों को फ़िल्टर करें।"
            )}
          </p>
        </div>
        <Link to="/eligibility">
          <Button variant="accent">
            <Sparkles className="h-4 w-4" />
            {t("Check Personal Eligibility", "व्यक्तिगत पात्रता जांचें")}
          </Button>
        </Link>
      </div>

      {/* Search & Filters */}
      <Card className="mb-8">
        <CardContent className="p-5 space-y-4">
          <form onSubmit={handleSearchSubmit} className="flex gap-2">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
              <Input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={t(
                  "Search e.g. 'PM KISAN', 'scholarship for college students', 'housing subsidy'...",
                  "खोजें जैसे 'पीएम किसान', 'छात्रवृत्ति', 'आवास सब्सिडी'..."
                )}
                className="pl-10"
              />
            </div>
            <Button type="submit">{t("Search", "खोजें")}</Button>
          </form>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <div>
              <label className="mb-1 flex items-center gap-1 text-xs font-medium text-slate-500">
                <Filter className="h-3 w-3" /> {t("Category", "श्रेणी")}
              </label>
              <Select value={category} onChange={(e) => setCategory(e.target.value)}>
                {SCHEME_CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </Select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-500">
                {t("Government Level", "सरकार का स्तर")}
              </label>
              <Select value={govLevel} onChange={(e) => setGovLevel(e.target.value)}>
                <option value="All">All Levels</option>
                <option value="Central">Central Government</option>
                <option value="State">State Government</option>
              </Select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-500">
                {t("State / UT", "राज्य / केंद्र शासित प्रदेश")}
              </label>
              <Select value={stateFilter} onChange={(e) => setStateFilter(e.target.value)}>
                <option value="All India">All India (Central + All States)</option>
                {INDIAN_STATES_AND_UTS.map((st) => (
                  <option key={st} value={st}>
                    {st}
                  </option>
                ))}
              </Select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-500">
                {t("Occupation", "व्यवसाय")}
              </label>
              <Select value={occupation} onChange={(e) => setOccupation(e.target.value)}>
                {OCCUPATIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </Select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-500">
                {t("Benefit Type", "लाभ का प्रकार")}
              </label>
              <Select value={benefitType} onChange={(e) => setBenefitType(e.target.value)}>
                {BENEFIT_TYPES.map((b) => (
                  <option key={b} value={b}>
                    {b}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <div className="flex items-center justify-between pt-1 text-xs text-slate-500">
            <span>
              {t(`Showing ${schemes.length} verified scheme(s)`, `${schemes.length} सत्यापित योजनाएं प्रदर्शित`)}
            </span>
            <button
              type="button"
              onClick={resetFilters}
              className="inline-flex items-center gap-1 text-slate-600 hover:text-slate-900 font-medium"
            >
              <X className="h-3.5 w-3.5" />
              {t("Reset filters", "फ़िल्टर रीसेट करें")}
            </button>
          </div>
        </CardContent>
      </Card>

      {/* Results Grid */}
      {error && (
        <div className="mb-6 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}
      {loading ? (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((n) => (
            <div
              key={n}
              className="h-72 animate-pulse rounded-2xl border border-slate-200 bg-white"
            />
          ))}
        </div>
      ) : schemes.length === 0 ? (
        <div className="space-y-6">
          <Card>
            <CardContent className="p-10 text-center">
              <p className="text-base font-semibold text-[#1E242B]">
                {t("No matching schemes found in local catalog", "स्थानीय कैटलॉग में कोई मेल खाती योजना नहीं मिली")}
              </p>
              <p className="mt-1 text-sm text-[#4A5568]">
                {t(
                  "Adjust your filters, query official .gov.in results below, or ask our AI assistant.",
                  "फ़िल्टर बदलें, नीचे आधिकारिक .gov.in परिणाम देखें या AI सहायक से पूछें।"
                )}
              </p>
              <div className="mt-5 flex justify-center gap-3">
                <Button variant="secondary" onClick={resetFilters}>
                  {t("Clear Filters", "फ़िल्टर साफ़ करें")}
                </Button>
                <Link to="/assistant">
                  <Button>{t("Ask AI Assistant", "AI सहायक से पूछें")}</Button>
                </Link>
              </div>
            </CardContent>
          </Card>

          {liveGovResults.length > 0 && (
            <Card className="border-[#BCE3C8] bg-[#FAF8F5]">
              <CardContent className="p-6 space-y-4">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Globe className="h-5 w-5 text-[#138808]" />
                    <h2 className="text-base font-bold text-[#1E242B]">
                      {t(
                        "Live Official .gov.in / .nic.in Portal Results",
                        "आधिकारिक .gov.in / .nic.in पोर्टल परिणाम"
                      )}
                    </h2>
                  </div>
                  <Badge variant="emerald">Verified Domain Only</Badge>
                </div>
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  {liveGovResults.map((hit) => {
                    const savedId = savedSchemeMap[hit.official_url];
                    return (
                      <div
                        key={hit.official_url}
                        className="rounded-xl border border-[#E5DFD5] bg-white p-4 space-y-2.5 flex flex-col justify-between"
                      >
                        <div>
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-xs font-semibold text-[#138808]">{hit.domain}</span>
                            <a
                              href={hit.official_url}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 text-xs text-[#E86F1F] hover:underline"
                            >
                              Open <ExternalLink className="h-3 w-3" />
                            </a>
                          </div>
                          <h3 className="mt-1 text-sm font-bold text-[#1E242B]">{hit.title}</h3>
                          <p className="mt-1 text-xs text-[#4A5568]">{hit.snippet}</p>
                        </div>
                        <div className="pt-2">
                          {savedId ? (
                            <Link to={`/schemes/${savedId}`}>
                              <Button size="sm" variant="secondary" className="w-full">
                                <CheckCircle2 className="h-3.5 w-3.5 text-[#138808]" />
                                {t(`Saved (${savedId}) — View`, `सहेजा गया (${savedId})`)}
                              </Button>
                            </Link>
                          ) : (
                            <Button
                              size="sm"
                              variant="accent"
                              className="w-full"
                              disabled={savingUrl === hit.official_url}
                              onClick={() => handleSaveOfficialResult(hit)}
                            >
                              <Database className="h-3.5 w-3.5" />
                              {savingUrl === hit.official_url
                                ? t("Saving...", "सहेजा जा रहा है...")
                                : t("Save to PolicyLens Database", "PolicyLens डेटाबेस में सहेजें")}
                            </Button>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
          {schemes.map((scheme) => {
            const { image, Icon, accentClass } = getCategoryVisual(scheme.category);
            return (
            <Card
              key={scheme.id}
              className="group overflow-hidden flex flex-col justify-between hover:border-[#D4CBBF] hover:shadow-card hover:-translate-y-0.5 transition-all"
            >
              <div className="relative h-32 w-full overflow-hidden bg-[#F3EFEA]">
                <img
                  src={image}
                  alt={scheme.category}
                  className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-[#1E242B]/80 via-[#1E242B]/20 to-transparent" />
                <div className="absolute bottom-2.5 left-4 right-4 flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-white/95 px-2.5 py-0.5 text-xs font-semibold text-[#1E242B] shadow-sm">
                    <Icon className={`h-3.5 w-3.5 ${accentClass}`} />
                    {scheme.category}
                  </span>
                  <Badge variant="emerald">{t("Verified", "सत्यापित")}</Badge>
                </div>
              </div>
              <CardContent className="p-6 flex-1 flex flex-col justify-between space-y-4">
                <div>
                  <div className="mb-2 flex items-center justify-between gap-2">
                    <Badge variant="neutral">{scheme.benefit_type}</Badge>
                    <span className="text-[11px] font-medium text-[#4A5568]">
                      {scheme.government_level} • {scheme.state_name}
                    </span>
                  </div>
                  <h2 className="text-base font-bold text-[#1E242B] leading-snug group-hover:text-[#E86F1F] transition-colors">
                    {language === "hi" ? scheme.name_hi : scheme.name}
                  </h2>
                  <p className="mt-2 text-sm text-[#4A5568] line-clamp-3">
                    {language === "hi"
                      ? scheme.short_description_hi
                      : scheme.short_description}
                  </p>
                </div>

                <div className="space-y-2.5 border-t border-[#E5DFD5] pt-4 text-xs">
                  <DocumentBadges documents={scheme.required_documents} />
                  <div className="flex items-start gap-2 text-[#4A5568]">
                    <Building2 className="h-3.5 w-3.5 mt-0.5 shrink-0 text-[#E86F1F]" />
                    <span className="line-clamp-1">{scheme.department}</span>
                  </div>
                  <div className="flex items-start gap-2 text-[#4A5568]">
                    <Users className="h-3.5 w-3.5 mt-0.5 shrink-0 text-[#138808]" />
                    <span className="line-clamp-1">{scheme.target_beneficiaries}</span>
                  </div>
                  <div className="rounded-xl border border-[#BCE3C8] bg-[#EAF7EE] p-2.5 text-[#0F5132]">
                    <span className="font-semibold">
                      {t("Key Benefit:", "मुख्य लाभ:")}{" "}
                    </span>
                    <span className="line-clamp-2">
                      {language === "hi" ? scheme.benefits_hi : scheme.benefits}
                    </span>
                  </div>
                  <div className="rounded-xl bg-[#FAF8F5] border border-[#E5DFD5] p-2.5 text-[#4A5568]">
                    <span className="font-semibold text-[#1E242B]">
                      {t("Eligibility:", "पात्रता:")}{" "}
                    </span>
                    <span className="line-clamp-2">
                      {language === "hi"
                        ? scheme.eligibility_summary_hi
                        : scheme.eligibility_summary}
                    </span>
                  </div>
                </div>

                <div className="pt-2 flex items-center gap-2">
                  <Link to={`/eligibility?scheme=${scheme.id}`} className="flex-1">
                    <Button variant="accent" size="sm" className="w-full">
                      {t("Check Eligibility", "पात्रता जांचें")}
                    </Button>
                  </Link>
                  <Link to={`/schemes/${scheme.id}`} className="flex-1">
                    <Button variant="secondary" size="sm" className="w-full justify-between">
                      {t("Details", "विवरण")}
                      <ArrowRight className="h-3.5 w-3.5" />
                    </Button>
                  </Link>
                </div>
              </CardContent>
            </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
