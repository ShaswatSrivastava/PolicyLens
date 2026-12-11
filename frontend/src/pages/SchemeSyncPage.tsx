import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Database,
  FileSpreadsheet,
  FileUp,
  Globe,
  PlusCircle,
  RefreshCw,
} from "lucide-react";
import { schemesApi } from "@/services/api";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { INDIAN_STATES_AND_UTS, SCHEME_CATEGORIES } from "@/constants/india";
import type { BulkImportResponse, CatalogStats } from "@/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Input, Select } from "@/components/ui/Input";
import { Progress } from "@/components/ui/Progress";

const CATEGORIES_ONLY = SCHEME_CATEGORIES.filter((c) => c !== "All");

export function SchemeSyncPage() {
  const { user, login } = useAuth();
  const { t } = useLanguage();

  const [mode, setMode] = useState<"text_url" | "pdf" | "bulk">("text_url");
  const [sourceUrl, setSourceUrl] = useState("");
  const [rawText, setRawText] = useState("");
  const [schemeId, setSchemeId] = useState("");
  const [category, setCategory] = useState("Agriculture");
  const [govLevel, setGovLevel] = useState("Central");
  const [stateName, setStateName] = useState("All India");
  const [pdfFile, setPdfFile] = useState<File | null>(null);

  // Bulk & Crawler state
  const [datasetFile, setDatasetFile] = useState<File | null>(null);
  const [crawlerUrls, setCrawlerUrls] = useState("");
  const [bulkProgress, setBulkProgress] = useState(0);
  const [bulkResult, setBulkResult] = useState<BulkImportResponse | null>(null);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<any | null>(null);
  const [scheduler, setScheduler] = useState<any | null>(null);
  const [stats, setStats] = useState<CatalogStats | null>(null);

  const loadStats = () => {
    schemesApi
      .catalogStats()
      .then(setStats)
      .catch(() => setStats(null));
  };

  useEffect(() => {
    schemesApi
      .schedulerStatus()
      .then(setScheduler)
      .catch(() => setScheduler(null));
    loadStats();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setResult(null);
    setBulkResult(null);

    if (!user) {
      setError(
        t(
          "Please sign in first (you can use the Demo Citizen Login above) to publish or import schemes.",
          "नई योजना प्रकाशित या आयात करने के लिए कृपया पहले साइन इन करें।"
        )
      );
      return;
    }

    setSubmitting(true);
    try {
      if (mode === "bulk") {
        setBulkProgress(25);
        const timer = window.setInterval(() => {
          setBulkProgress((p) => (p < 85 ? p + 10 : p));
        }, 400);
        try {
          let bulkRes: BulkImportResponse;
          if (datasetFile) {
            const fd = new FormData();
            fd.append("file", datasetFile);
            fd.append("default_category", category);
            fd.append("default_state", govLevel === "State" ? stateName : "All India");
            bulkRes = await schemesApi.bulkImport(fd);
          } else {
            const urls = crawlerUrls
              .split(/\r?\n|,/)
              .map((u) => u.trim())
              .filter(Boolean);
            bulkRes = await schemesApi.crawlerSync({
              urls: urls.length > 0 ? urls : undefined,
              category_hint: category,
              state_hint: govLevel === "State" ? stateName : "All India",
              limit: 5,
            });
          }
          setBulkProgress(100);
          setBulkResult(bulkRes);
          loadStats();
        } finally {
          window.clearInterval(timer);
        }
      } else if (mode === "pdf") {
        if (!pdfFile) {
          setError("Please select a PDF file.");
          setSubmitting(false);
          return;
        }
        const fd = new FormData();
        fd.append("file", pdfFile);
        fd.append("source_url", sourceUrl || "https://www.myscheme.gov.in");
        if (schemeId.trim()) fd.append("scheme_id", schemeId.trim());
        fd.append("category", category);
        fd.append("government_level", govLevel);
        fd.append("state_name", govLevel === "State" ? stateName : "All India");
        const res = await schemesApi.ingestPdf(fd);
        setResult(res);
        loadStats();
      } else {
        if (!sourceUrl.trim() && rawText.trim().length < 20) {
          setError("Provide a valid official URL or paste at least 20 characters of scheme text.");
          setSubmitting(false);
          return;
        }
        const res = await schemesApi.ingest({
          source_url: sourceUrl.trim() || undefined,
          raw_text: rawText.trim() || undefined,
          scheme_id: schemeId.trim() || undefined,
          category,
          government_level: govLevel,
          state_name: govLevel === "State" ? stateName : "All India",
        });
        setResult(res);
        loadStats();
      }
    } catch (err: any) {
      setBulkProgress(0);
      setError(
        err?.response?.data?.detail ||
          "Could not process scheme source. Check inputs and try again."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <Badge variant="blue" className="mb-2">
            <PlusCircle className="h-3.5 w-3.5" />
            {t("Dynamic Scheme & Bulk Crawler Pipeline", "डायनामिक योजना और बल्क सिंक पाइपलाइन")}
          </Badge>
          <h1 className="text-3xl font-bold tracking-tight text-[#1E242B]">
            {t("Add, Bulk Import & Sync Government Schemes", "नई सरकारी योजनाएं जोड़ें और सिंक करें")}
          </h1>
          <p className="mt-1 text-sm text-[#4A5568]">
            {t(
              "Ingest individual official URLs/PDFs, upload CSV/JSON datasets (data.gov.in / myScheme), or run the automated .gov.in portal crawler.",
              "नई केंद्रीय या राज्य योजना का URL, PDF, CSV/JSON डेटासेट अपलोड करें या आधिकारिक पोर्टल सिंक चलाएं।"
            )}
          </p>
        </div>
      </div>

      {/* Live Catalog & Vector Index Counters */}
      {stats && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Card>
            <CardContent className="p-4">
              <div className="text-xs font-medium text-[#4A5568]">
                {t("Total Schemes Indexed", "कुल सूचीबद्ध योजनाएं")}
              </div>
              <div className="mt-1 text-2xl font-bold text-[#1E242B]">{stats.total_schemes}</div>
              <div className="text-[11px] text-[#138808]">
                {stats.central_schemes} Central • {stats.state_schemes} State
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-4">
              <div className="text-xs font-medium text-[#4A5568]">
                {t("States / UTs Covered", "राज्य / केंद्र शासित प्रदेश")}
              </div>
              <div className="mt-1 text-2xl font-bold text-[#E86F1F]">{stats.states_covered.length}</div>
              <div className="text-[11px] text-[#4A5568]">Pan-India Coverage</div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-4">
              <div className="text-xs font-medium text-[#4A5568]">
                {t("Categories Covered", "कवर श्रेणियां")}
              </div>
              <div className="mt-1 text-2xl font-bold text-[#1E242B]">{stats.categories.length}</div>
              <div className="text-[11px] text-[#4A5568]">Multi-sector Welfare</div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-4">
              <div className="text-xs font-medium text-[#4A5568]">
                {t("ChromaDB RAG Chunks", "ChromaDB RAG चंक्स")}
              </div>
              <div className="mt-1 text-2xl font-bold text-[#138808]">{stats.chroma_chunks}</div>
              <div className="text-[11px] text-[#4A5568]">{stats.total_kb_documents} KB Docs</div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* APScheduler Daily Sync Status */}
      {scheduler && (
        <Card className="bg-[#FFF3EA]/50 border-[#F6D5BE]">
          <CardContent className="p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="flex items-center gap-2 text-[#1E242B]">
              <Clock className="h-4 w-4 text-[#E86F1F]" />
              <span>
                <strong>Daily Auto-Sync Scheduler (APScheduler):</strong>{" "}
                {scheduler.scheduler_running ? "Active (24h interval)" : "Standby"} • Job:{" "}
                <code>{scheduler.job_id}</code>
              </span>
            </div>
            <Badge variant="emerald">
              <RefreshCw className="h-3 w-3" />
              {scheduler.status}
            </Badge>
          </CardContent>
        </Card>
      )}

      {!user && (
        <Card className="border-[#F6D5BE] bg-[#FFF8E6]">
          <CardContent className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-[#1E242B]">
            <span>
              {t(
                "Authentication is required to publish or bulk import schemes into the database.",
                "डेटाबेस में नई योजना जोड़ने या बल्क आयात के लिए लॉगिन आवश्यक है।"
              )}
            </span>
            <div className="flex gap-2">
              <Button
                size="sm"
                variant="accent"
                onClick={() => login("demo@policylens.in", "DemoPass@123")}
              >
                {t("Sign in as Demo User", "डेमो लॉगिन")}
              </Button>
              <Link to="/login">
                <Button size="sm" variant="secondary">
                  {t("Login", "लॉगिन")}
                </Button>
              </Link>
            </div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardContent className="p-6 space-y-5">
          <div className="flex flex-wrap gap-2 border-b border-[#E5DFD5] pb-4">
            <button
              type="button"
              onClick={() => setMode("text_url")}
              className={`inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 text-xs font-semibold transition-colors ${
                mode === "text_url"
                  ? "bg-[#E86F1F] text-white"
                  : "bg-[#F3EFEA] text-[#4A5568] hover:text-[#1E242B]"
              }`}
            >
              <Globe className="h-3.5 w-3.5" />
              {t("URL or Press Release Text", "URL या प्रेस विज्ञप्ति टेक्स्ट")}
            </button>
            <button
              type="button"
              onClick={() => setMode("pdf")}
              className={`inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 text-xs font-semibold transition-colors ${
                mode === "pdf"
                  ? "bg-[#E86F1F] text-white"
                  : "bg-[#F3EFEA] text-[#4A5568] hover:text-[#1E242B]"
              }`}
            >
              <FileUp className="h-3.5 w-3.5" />
              {t("Upload Scheme PDF", "योजना PDF अपलोड करें")}
            </button>
            <button
              type="button"
              onClick={() => setMode("bulk")}
              className={`inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 text-xs font-semibold transition-colors ${
                mode === "bulk"
                  ? "bg-[#E86F1F] text-white"
                  : "bg-[#F3EFEA] text-[#4A5568] hover:text-[#1E242B]"
              }`}
            >
              <FileSpreadsheet className="h-3.5 w-3.5" />
              {t("Bulk Import / Sync Portal", "बल्क आयात / पोर्टल सिंक")}
            </button>
          </div>

          {error && (
            <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {result && (
            <div className="rounded-2xl border border-[#BCE3C8] bg-[#EAF7EE] p-4 space-y-2 text-xs text-[#0F5132]">
              <div className="flex items-center gap-2 font-bold text-sm">
                <CheckCircle2 className="h-4 w-4" />
                <span>{result.message}</span>
              </div>
              <div>
                Scheme ID: <strong>{result.scheme_id}</strong> • Rules Extracted:{" "}
                <strong>{result.rules_count}</strong> • Documents:{" "}
                <strong>{result.documents_count}</strong> • ChromaDB Chunks:{" "}
                <strong>{result.chunks_indexed}</strong> • Parser:{" "}
                <code>{result.parser_mode}</code>
              </div>
              <div className="pt-1 flex gap-3">
                <Link to={`/schemes/${result.scheme_id}`} className="font-semibold underline">
                  Open Scheme Details →
                </Link>
                <Link to={`/eligibility?scheme=${result.scheme_id}`} className="font-semibold underline">
                  Test Eligibility Now →
                </Link>
              </div>
            </div>
          )}

          {submitting && mode === "bulk" && (
            <div className="space-y-2 rounded-xl border border-[#E5DFD5] bg-[#FAF8F5] p-4">
              <div className="flex items-center justify-between text-xs font-medium text-[#1E242B]">
                <span>{t("Batch parsing & indexing into SQL + ChromaDB...", "बल्क डेटा पार्स और इंडेक्स हो रहा है...")}</span>
                <span>{bulkProgress}%</span>
              </div>
              <Progress value={bulkProgress} />
            </div>
          )}

          {bulkResult && (
            <div className="rounded-2xl border border-[#BCE3C8] bg-[#EAF7EE] p-4 space-y-3 text-xs text-[#0F5132]">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-bold text-sm">
                  <Database className="h-4 w-4" />
                  <span>
                    Batch Sync Complete ({bulkResult.source_name}): {bulkResult.imported_count} imported,{" "}
                    {bulkResult.skipped_count} skipped, {bulkResult.failed_count} failed
                  </span>
                </div>
                <Badge variant="emerald">
                  Total Indexed: {bulkResult.total_schemes_in_db} Schemes
                </Badge>
              </div>
              {bulkResult.items.length > 0 && (
                <div className="max-h-48 overflow-y-auto rounded-xl border border-[#BCE3C8] bg-white divide-y divide-[#E5DFD5]">
                  {bulkResult.items.map((item, i) => (
                    <div key={i} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-[#1E242B]">
                      <span className="font-medium">
                        {item.name || item.url || `Row ${item.row || i + 1}`}
                        {item.scheme_id ? ` (${item.scheme_id})` : ""}
                      </span>
                      <span className="text-[11px] text-[#4A5568]">
                        {item.status === "imported"
                          ? `Imported • ${item.chunks_indexed || 0} chunks (${item.parser_mode})`
                          : `${item.status}: ${item.error || ""}`}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
              {mode !== "bulk" && (
                <div>
                  <label className="mb-1 block text-xs font-medium text-[#1E242B]">
                    {t("Scheme ID (optional)", "योजना ID (वैकल्पिक)")}
                  </label>
                  <Input
                    placeholder="e.g. PM_SURYA_GHAR"
                    value={schemeId}
                    onChange={(e) => setSchemeId(e.target.value)}
                  />
                </div>
              )}
              <div>
                <label className="mb-1 block text-xs font-medium text-[#1E242B]">
                  {t("Default Category", "श्रेणी")}
                </label>
                <Select value={category} onChange={(e) => setCategory(e.target.value)}>
                  {CATEGORIES_ONLY.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </Select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[#1E242B]">
                  {t("Government Level", "सरकार का स्तर")}
                </label>
                <Select
                  value={govLevel}
                  onChange={(e) => {
                    const val = e.target.value;
                    setGovLevel(val);
                    if (val === "Central") setStateName("All India");
                    else if (stateName === "All India") setStateName("Madhya Pradesh");
                  }}
                >
                  <option value="Central">Central (All India)</option>
                  <option value="State">State / UT</option>
                </Select>
              </div>
              {govLevel === "State" && (
                <div>
                  <label className="mb-1 block text-xs font-medium text-[#1E242B]">
                    {t("State / UT", "राज्य / केंद्र शासित प्रदेश")}
                  </label>
                  <Select value={stateName} onChange={(e) => setStateName(e.target.value)}>
                    {INDIAN_STATES_AND_UTS.map((s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    ))}
                  </Select>
                </div>
              )}
            </div>

            {mode === "bulk" ? (
              <div className="space-y-4">
                <div>
                  <label className="mb-1 block text-xs font-medium text-[#1E242B]">
                    {t(
                      "Option A: Upload CSV or JSON Dataset (data.gov.in / myScheme / custom export)",
                      "विकल्प A: CSV या JSON डेटासेट अपलोड करें"
                    )}
                  </label>
                  <input
                    type="file"
                    accept=".csv,.json,application/json,text/csv"
                    onChange={(e) => setDatasetFile(e.target.files?.[0] || null)}
                    className="block w-full rounded-xl border border-[#E5DFD5] bg-[#FAF8F5] p-3 text-xs text-[#1E242B]"
                  />
                  {datasetFile && (
                    <div className="mt-1.5 flex items-center justify-between text-xs text-[#138808]">
                      <span>Selected: {datasetFile.name}</span>
                      <button
                        type="button"
                        onClick={() => setDatasetFile(null)}
                        className="underline text-[#4A5568]"
                      >
                        Clear file
                      </button>
                    </div>
                  )}
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-[#1E242B]">
                    {t(
                      "Option B: Live Official Portal / RSS Crawl URLs (leave blank to sync built-in myScheme, PIB RSS & India.gov.in feeds)",
                      "विकल्प B: आधिकारिक .gov.in पोर्टल URL (खाली छोड़ने पर डिफ़ॉल्ट सरकारी फ़ीड सिंक होंगे)"
                    )}
                  </label>
                  <textarea
                    rows={3}
                    value={crawlerUrls}
                    onChange={(e) => setCrawlerUrls(e.target.value)}
                    placeholder="https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Reg=3&#10;https://www.myscheme.gov.in"
                    disabled={Boolean(datasetFile)}
                    className="w-full rounded-xl border border-[#E5DFD5] bg-white p-3 text-xs text-[#1E242B] placeholder:text-[#8A94A3] focus:border-[#E86F1F] focus:outline-none disabled:opacity-50"
                  />
                </div>
              </div>
            ) : (
              <>
                <div>
                  <label className="mb-1 block text-xs font-medium text-[#1E242B]">
                    {t("Official Government URL", "आधिकारिक सरकारी पोर्टल URL")}
                  </label>
                  <Input
                    type="url"
                    placeholder="https://pmsuryaghar.gov.in"
                    value={sourceUrl}
                    onChange={(e) => setSourceUrl(e.target.value)}
                  />
                </div>

                {mode === "text_url" ? (
                  <div>
                    <label className="mb-1 block text-xs font-medium text-[#1E242B]">
                      {t("Official Press Release / Guideline Text", "प्रेस विज्ञप्ति / दिशानिर्देश टेक्स्ट")}
                    </label>
                    <textarea
                      rows={6}
                      value={rawText}
                      onChange={(e) => setRawText(e.target.value)}
                      placeholder="Paste scheme eligibility rules, annual income limits, age criteria, exclusions, and required documents..."
                      className="w-full rounded-xl border border-[#E5DFD5] bg-white p-3.5 text-sm text-[#1E242B] placeholder:text-[#8A94A3] focus:border-[#E86F1F] focus:outline-none focus:ring-2 focus:ring-[#E86F1F]/20"
                    />
                  </div>
                ) : (
                  <div>
                    <label className="mb-1 block text-xs font-medium text-[#1E242B]">
                      {t("Select Official Scheme PDF", "आधिकारिक योजना PDF चुनें")}
                    </label>
                    <input
                      type="file"
                      accept=".pdf,application/pdf"
                      onChange={(e) => setPdfFile(e.target.files?.[0] || null)}
                      className="block w-full rounded-xl border border-[#E5DFD5] bg-[#FAF8F5] p-3 text-xs text-[#1E242B]"
                    />
                  </div>
                )}
              </>
            )}

            <Button type="submit" variant="accent" size="lg" disabled={submitting}>
              {submitting
                ? t("Processing & Indexing...", "प्रक्रिया और इंडेक्सिंग जारी है...")
                : mode === "bulk"
                ? datasetFile
                  ? t("Run Bulk CSV/JSON Import", "CSV/JSON बल्क आयात शुरू करें")
                  : t("Sync Live .gov.in Portal Batch", "लाइव .gov.in पोर्टल सिंक चलाएं")
                : t("Publish Scheme to Engine & RAG", "योजना प्रकाशित करें")}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
