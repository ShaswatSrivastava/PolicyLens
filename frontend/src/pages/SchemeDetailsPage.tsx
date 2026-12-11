import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Calendar,
  CheckCircle2,
  CheckSquare,
  ExternalLink,
  FileText,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { checklistsApi, schemesApi } from "@/services/api";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import type { SchemeDetail } from "@/types";
import { formatDateShort } from "@/utils/cn";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";

export function SchemeDetailsPage() {
  const { id } = useParams<{ id: string }>();
  const { user } = useAuth();
  const { language, t } = useLanguage();
  const navigate = useNavigate();

  const [scheme, setScheme] = useState<SchemeDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [creatingChecklist, setCreatingChecklist] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    schemesApi
      .detail(id, language)
      .then((res) => setScheme(res))
      .catch(() => setScheme(null))
      .finally(() => setLoading(false));
  }, [id, language]);

  const handleGenerateChecklist = async () => {
    if (!scheme) return;
    if (!user) {
      navigate("/login", { state: { from: { pathname: `/schemes/${scheme.id}` } } });
      return;
    }
    setCreatingChecklist(true);
    setActionError(null);
    try {
      await checklistsApi.create(scheme.id);
      navigate("/checklists");
    } catch {
      setActionError(
        t(
          "Could not generate checklist right now. Please try again.",
          "चेकलिस्ट नहीं बन सकी। कृपया पुनः प्रयास करें।"
        )
      );
    } finally {
      setCreatingChecklist(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-12">
        <div className="h-64 animate-pulse rounded-2xl border border-slate-200 bg-white" />
      </div>
    );
  }

  if (!scheme) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16 text-center">
        <h1 className="text-2xl font-bold text-slate-900">Scheme not found</h1>
        <Link to="/schemes" className="mt-4 inline-block">
          <Button variant="secondary">Back to Explore Schemes</Button>
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8">
      <Link
        to="/schemes"
        className="mb-6 inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
      >
        <ArrowLeft className="h-4 w-4" />
        {t("Back to all schemes", "सभी योजनाओं पर वापस जाएं")}
      </Link>

      {/* Header Card */}
      <Card className="mb-8">
        <CardContent className="p-8">
          <div className="flex flex-wrap items-center gap-2 mb-4">
            <Badge variant="blue">{scheme.category}</Badge>
            <Badge variant="violet">{scheme.government_level}</Badge>
            <Badge variant="emerald">
              <ShieldCheck className="h-3.5 w-3.5" />
              {t("Verified", "सत्यापित")} • {formatDateShort(scheme.last_verified_at)}
            </Badge>
          </div>

          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#1E242B]">
            {language === "hi" ? scheme.name_hi : scheme.name}
          </h1>
          <p className="mt-1 text-sm font-medium text-[#4A5568]">
            {scheme.department} • {scheme.state_name}
          </p>

          <p className="mt-4 text-base leading-relaxed text-[#4A5568]">
            {language === "hi" ? scheme.description_hi : scheme.description}
          </p>

          <div className="mt-6 flex flex-wrap gap-3">
            <Button
              variant="accent"
              onClick={() => navigate(`/eligibility?scheme=${scheme.id}`)}
            >
              <Sparkles className="h-4 w-4" />
              {t("Check My Eligibility", "मेरी पात्रता जांचें")}
            </Button>
            <Button
              variant="primary"
              onClick={handleGenerateChecklist}
              disabled={creatingChecklist}
            >
              <CheckSquare className="h-4 w-4" />
              {creatingChecklist
                ? t("Generating...", "तैयार हो रहा है...")
                : t("Generate Document Checklist", "दस्तावेज़ चेकलिस्ट बनाएं")}
            </Button>
            <a href={scheme.official_url} target="_blank" rel="noreferrer">
              <Button variant="secondary">
                {t("Official Website", "आधिकारिक वेबसाइट")}
                <ExternalLink className="h-4 w-4" />
              </Button>
            </a>
          </div>
          {actionError && (
            <p className="mt-3 text-xs font-medium text-rose-600">{actionError}</p>
          )}
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-6">
          {/* Benefits */}
          <Card>
            <CardContent className="p-6">
              <h2 className="text-lg font-semibold text-slate-900 mb-3">
                {t("Key Benefits", "मुख्य लाभ")}
              </h2>
              <p className="text-sm leading-relaxed text-slate-700">
                {language === "hi" ? scheme.benefits_hi : scheme.benefits}
              </p>
            </CardContent>
          </Card>

          {/* Eligibility & Exclusions */}
          <Card>
            <CardContent className="p-6 space-y-5">
              <div>
                <h2 className="text-lg font-semibold text-slate-900 mb-2">
                  {t("Eligibility Criteria", "पात्रता मानदंड")}
                </h2>
                <p className="text-sm leading-relaxed text-slate-700">
                  {language === "hi"
                    ? scheme.eligibility_summary_hi
                    : scheme.eligibility_summary}
                </p>
              </div>

              {scheme.exclusion_summary.length > 0 && (
                <div className="rounded-xl border border-amber-200/80 bg-amber-50/60 p-4">
                  <h3 className="flex items-center gap-2 text-sm font-semibold text-amber-900 mb-2">
                    <AlertTriangle className="h-4 w-4" />
                    {t("Exclusion Criteria", "अपवर्जन (कौन पात्र नहीं हैं)")}
                  </h3>
                  <ul className="space-y-1.5 text-sm text-amber-900/90 list-disc pl-5">
                    {scheme.exclusion_summary.map((ex, i) => (
                      <li key={i}>{ex}</li>
                    ))}
                  </ul>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Required Documents */}
          <Card>
            <CardContent className="p-6">
              <h2 className="flex items-center gap-2 text-lg font-semibold text-slate-900 mb-4">
                <FileText className="h-5 w-5 text-blue-600" />
                {t("Verified Required Documents", "आवश्यक दस्तावेज़")}
              </h2>
              <div className="space-y-3">
                {scheme.required_documents.map((doc) => (
                  <div
                    key={doc.id}
                    className="flex items-start justify-between gap-4 rounded-xl border border-slate-200/80 p-4"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                        <span className="text-sm font-semibold text-slate-900">
                          {language === "hi" ? doc.document_name_hi : doc.document_name}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-slate-600 pl-6">
                        {doc.description}
                      </p>
                      {doc.condition_note && (
                        <p className="mt-1 text-xs font-medium text-blue-700 pl-6">
                          Note: {doc.condition_note}
                        </p>
                      )}
                    </div>
                    <Badge variant={doc.is_mandatory ? "blue" : "neutral"}>
                      {doc.is_mandatory
                        ? t("Mandatory", "अनिवार्य")
                        : t("Conditional", "शर्त आधारित")}
                    </Badge>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          {/* Application Procedure */}
          <Card>
            <CardContent className="p-6">
              <h2 className="text-lg font-semibold text-slate-900 mb-4">
                {t("Application Procedure", "आवेदन प्रक्रिया")}
              </h2>
              <ol className="space-y-3">
                {scheme.application_process.map((step, idx) => (
                  <li key={idx} className="flex items-start gap-3 text-sm text-slate-700">
                    <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#E86F1F] text-xs font-semibold text-white">
                      {idx + 1}
                    </span>
                    <span className="pt-0.5 leading-relaxed">{step}</span>
                  </li>
                ))}
              </ol>
            </CardContent>
          </Card>
        </div>

        {/* Right Column */}
        <div className="space-y-6">
          <Card>
            <CardContent className="p-6 space-y-4">
              <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
                {t("Official Verification", "आधिकारिक सत्यापन")}
              </h3>
              <div className="flex items-start gap-2.5 text-sm text-slate-700">
                <Calendar className="h-4 w-4 mt-0.5 text-slate-400 shrink-0" />
                <div>
                  <div className="font-medium text-slate-900">
                    {t("Important Dates", "महत्वपूर्ण तिथियां")}
                  </div>
                  <div className="text-xs text-slate-600 mt-0.5">
                    {scheme.important_dates}
                  </div>
                </div>
              </div>
              {scheme.eligibility_rule && (
                <div className="rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
                  <div className="font-semibold text-slate-800">
                    {t("Rule Source:", "नियम स्रोत:")}
                  </div>
                  <div className="mt-1 break-all">{scheme.eligibility_rule.rule_source}</div>
                </div>
              )}
              <a
                href={scheme.official_url}
                target="_blank"
                rel="noreferrer"
                className="block"
              >
                <Button variant="secondary" className="w-full justify-between">
                  {t("Open Official Portal", "आधिकारिक पोर्टल खोलें")}
                  <ExternalLink className="h-4 w-4" />
                </Button>
              </a>
            </CardContent>
          </Card>

          {scheme.related_schemes.length > 0 && (
            <Card>
              <CardContent className="p-6 space-y-3">
                <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
                  {t("Related Schemes", "संबंधित योजनाएं")}
                </h3>
                {scheme.related_schemes.map((rel) => (
                  <Link
                    key={rel.id}
                    to={`/schemes/${rel.id}`}
                    className="block rounded-xl border border-slate-200/80 p-3.5 hover:border-slate-300 hover:bg-slate-50/70 transition-colors"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-slate-900 line-clamp-1">
                        {language === "hi" ? rel.name_hi : rel.name}
                      </span>
                      <ArrowRight className="h-3.5 w-3.5 text-slate-400 shrink-0" />
                    </div>
                    <p className="mt-1 text-xs text-slate-500 line-clamp-2">
                      {language === "hi" ? rel.short_description_hi : rel.short_description}
                    </p>
                  </Link>
                ))}
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
