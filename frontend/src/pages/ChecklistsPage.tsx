import { useEffect, useState } from "react";
import {
  CheckSquare,
  ExternalLink,
  Plus,
  Square,
  Trash2,
} from "lucide-react";
import { checklistsApi, schemesApi } from "@/services/api";
import { useLanguage } from "@/context/LanguageContext";
import type { Checklist, SchemeSummary } from "@/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Select } from "@/components/ui/Input";
import { Progress } from "@/components/ui/Progress";

export function ChecklistsPage() {
  const { language, t } = useLanguage();
  const [checklists, setChecklists] = useState<Checklist[]>([]);
  const [schemes, setSchemes] = useState<SchemeSummary[]>([]);
  const [selectedSchemeId, setSelectedSchemeId] = useState("");
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [clRes, schRes] = await Promise.all([
        checklistsApi.list(),
        schemesApi.list(),
      ]);
      setChecklists(clRes);
      setSchemes(schRes.schemes);
      if (schRes.schemes.length > 0 && !selectedSchemeId) {
        setSelectedSchemeId(schRes.schemes[0].id);
      }
    } catch {
      setError(
        t(
          "Could not load checklists. Please check your connection and try again.",
          "चेकलिस्ट लोड नहीं हो सकी। कृपया पुनः प्रयास करें।"
        )
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleCreate = async () => {
    if (!selectedSchemeId) return;
    setCreating(true);
    try {
      const created = await checklistsApi.create(selectedSchemeId);
      setChecklists((prev) => {
        const exists = prev.some((c) => c.id === created.id);
        return exists ? prev : [created, ...prev];
      });
    } finally {
      setCreating(false);
    }
  };

  const toggleItem = async (checklist: Checklist, documentId: number) => {
    const updatedItems = checklist.items.map((item) =>
      item.document_id === documentId
        ? { ...item, completed: !item.completed }
        : item
    );
    const updated = await checklistsApi.update(checklist.id, {
      items: updatedItems,
    });
    setChecklists((prev) =>
      prev.map((c) => (c.id === updated.id ? updated : c))
    );
  };

  const handleDelete = async (id: number) => {
    await checklistsApi.remove(id);
    setChecklists((prev) => prev.filter((c) => c.id !== id));
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-[#1E242B]">
            {t("Document Checklist Generator", "दस्तावेज़ चेकलिस्ट जनरेटर")}
          </h1>
          <p className="mt-1 text-sm text-[#4A5568]">
            {t(
              "Personalized checklists generated strictly from each scheme's verified document requirements.",
              "प्रत्येक योजना की सत्यापित आवश्यकताओं के अनुसार तैयार व्यक्तिगत दस्तावेज़ चेकलिस्ट।"
            )}
          </p>
        </div>

        <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2 w-full sm:w-auto">
          <Select
            aria-label={t("Select scheme for checklist", "चेकलिस्ट के लिए योजना चुनें")}
            value={selectedSchemeId}
            onChange={(e) => setSelectedSchemeId(e.target.value)}
            className="w-full sm:w-64"
          >
            {schemes.map((s) => (
              <option key={s.id} value={s.id}>
                {language === "hi" ? s.name_hi : s.name}
              </option>
            ))}
          </Select>
          <Button variant="accent" onClick={handleCreate} disabled={creating || !selectedSchemeId}>
            <Plus className="h-4 w-4" />
            {t("Generate", "बनाएं")}
          </Button>
        </div>
      </div>

      {error && (
        <div className="flex items-center justify-between rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          <span>{error}</span>
          <Button size="sm" variant="secondary" onClick={loadData}>
            {t("Retry", "पुनः प्रयास")}
          </Button>
        </div>
      )}

      {loading ? (
        <div className="h-48 animate-pulse rounded-2xl border border-slate-200 bg-white" />
      ) : checklists.length === 0 ? (
        <Card>
          <CardContent className="p-12 text-center space-y-3">
            <CheckSquare className="mx-auto h-10 w-10 text-slate-300" />
            <h2 className="text-base font-semibold text-slate-900">
              {t("No saved checklists yet", "अभी कोई चेकलिस्ट सहेजी नहीं गई है")}
            </h2>
            <p className="text-sm text-slate-500">
              {t(
                "Select any scheme above and click Generate to start tracking your required documents.",
                "ऊपर से कोई योजना चुनें और आवश्यक दस्तावेज़ ट्रैक करने के लिए 'बनाएं' पर क्लिक करें।"
              )}
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-6">
          {checklists.map((cl) => (
            <Card key={cl.id}>
              <CardContent className="p-6 space-y-5">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="space-y-1 flex-1">
                    <div className="flex items-center gap-2">
                      <h2 className="text-lg font-semibold text-slate-900">
                        {language === "hi"
                          ? cl.scheme_name_hi || cl.scheme_id
                          : cl.scheme_name || cl.scheme_id}
                      </h2>
                      <Badge variant={cl.progress === 100 ? "emerald" : "blue"}>
                        {Math.round(cl.progress)}% {t("Ready", "पूर्ण")}
                      </Badge>
                    </div>
                    <Progress value={cl.progress} className="max-w-md" />
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    {cl.official_url && (
                      <a href={cl.official_url} target="_blank" rel="noreferrer">
                        <Button size="sm" variant="secondary">
                          {t("Apply Online", "ऑनलाइन आवेदन")}
                          <ExternalLink className="h-3.5 w-3.5" />
                        </Button>
                      </a>
                    )}
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => handleDelete(cl.id)}
                      title="Delete checklist"
                    >
                      <Trash2 className="h-4 w-4 text-rose-600" />
                    </Button>
                  </div>
                </div>

                <div className="space-y-2.5">
                  {cl.items.map((item) => (
                    <button
                      key={item.document_id}
                      type="button"
                      onClick={() => toggleItem(cl, item.document_id)}
                      className={`flex w-full items-start gap-3 rounded-xl border p-3.5 text-left transition-colors ${
                        item.completed
                          ? "border-emerald-200 bg-emerald-50/40"
                          : "border-slate-200/80 bg-white hover:bg-slate-50"
                      }`}
                    >
                      {item.completed ? (
                        <CheckSquare className="h-5 w-5 text-emerald-600 shrink-0 mt-0.5" />
                      ) : (
                        <Square className="h-5 w-5 text-slate-400 shrink-0 mt-0.5" />
                      )}
                      <div className="flex-1">
                        <div className="flex items-center justify-between gap-2">
                          <span
                            className={`text-sm font-medium ${
                              item.completed
                                ? "line-through text-slate-500"
                                : "text-slate-900"
                            }`}
                          >
                            {language === "hi"
                              ? item.document_name_hi
                              : item.document_name}
                          </span>
                          <Badge variant={item.is_mandatory ? "blue" : "neutral"}>
                            {item.is_mandatory
                              ? t("Mandatory", "अनिवार्य")
                              : t("Conditional", "शर्त आधारित")}
                          </Badge>
                        </div>
                        <p className="mt-1 text-xs text-slate-600">
                          {item.description}
                        </p>
                        {item.condition_note && (
                          <p className="mt-0.5 text-xs font-medium text-blue-700">
                            {item.condition_note}
                          </p>
                        )}
                      </div>
                    </button>
                  ))}
                </div>

                {cl.application_process.length > 0 && (
                  <div className="rounded-xl bg-slate-50 p-4 text-xs text-slate-700">
                    <div className="font-semibold text-slate-900 mb-2">
                      {t("Application Instructions:", "आवेदन निर्देश:")}
                    </div>
                    <ol className="list-decimal pl-4 space-y-1">
                      {cl.application_process.map((step, idx) => (
                        <li key={idx}>{step}</li>
                      ))}
                    </ol>
                  </div>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
