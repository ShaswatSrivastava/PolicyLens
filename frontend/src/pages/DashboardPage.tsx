import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  CheckCircle2,
  CheckSquare,
  Clock,
  MessageSquareText,
  Sparkles,
  UserCheck,
} from "lucide-react";
import { authApi } from "@/services/api";
import { useLanguage } from "@/context/LanguageContext";
import type { ChatConversationSummary, Checklist, User } from "@/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Progress } from "@/components/ui/Progress";

interface DashboardData {
  user: User;
  eligible_schemes: Array<{
    id: string;
    name: string;
    name_hi: string;
    category: string;
    benefits: string;
    benefits_hi: string;
    official_url: string;
    status: string;
    explanation: string;
  }>;
  recommended_schemes: Array<{
    id: string;
    name: string;
    name_hi: string;
    category: string;
    benefits: string;
    benefits_hi: string;
    official_url: string;
    status: string;
    explanation: string;
  }>;
  checklists: Checklist[];
  recently_viewed: Array<{
    id: string;
    name: string;
    name_hi: string;
    category: string;
    viewed_at: string;
  }>;
  recent_conversations: ChatConversationSummary[];
}

export function DashboardPage() {
  const { language, t } = useLanguage();
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    authApi
      .dashboard()
      .then(setData)
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 gap-6 md:grid-cols-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-40 animate-pulse rounded-2xl bg-white border border-slate-200" />
          ))}
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12 text-center">
        <p className="text-slate-600">Unable to load dashboard overview.</p>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
      {/* Welcome & Profile Completion */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#1E242B]">
            {t(`Welcome back, ${data.user.name}`, `वापसी पर स्वागत है, ${data.user.name}`)}
          </h1>
          <p className="mt-1 text-sm text-[#4A5568]">
            {t(
              "Your personalized eligibility status, document checklists, and AI insights.",
              "आपकी व्यक्तिगत पात्रता स्थिति, दस्तावेज़ चेकलिस्ट और AI सारांश।"
            )}
          </p>
        </div>

        <div className="flex flex-wrap gap-2.5">
          <Link to="/eligibility">
            <Button variant="accent">
              <Sparkles className="h-4 w-4" />
              {t("Quick Eligibility Checker", "त्वरित पात्रता जांच")}
            </Button>
          </Link>
          <Link to="/assistant">
            <Button variant="secondary">
              <MessageSquareText className="h-4 w-4" />
              {t("Ask AI Assistant", "AI सहायक से पूछें")}
            </Button>
          </Link>
        </div>
      </div>

      {/* KPI Row */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardContent className="p-5 space-y-3">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>{t("Profile Completion", "प्रोफ़ाइल पूर्णता")}</span>
              <UserCheck className="h-4 w-4 text-blue-600" />
            </div>
            <div className="text-2xl font-bold text-slate-900">
              {data.user.profile_completion}%
            </div>
            <Progress value={data.user.profile_completion} />
            {data.user.profile_completion < 100 && (
              <Link to="/eligibility" className="inline-block text-xs font-medium text-blue-600 hover:underline">
                {t("Complete profile →", "प्रोफ़ाइल पूरी करें →")}
              </Link>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5 space-y-2">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>{t("Eligible Schemes", "पात्र योजनाएं")}</span>
              <CheckCircle2 className="h-4 w-4 text-emerald-600" />
            </div>
            <div className="text-2xl font-bold text-slate-900">
              {data.eligible_schemes.length}
            </div>
            <Link to="/schemes" className="inline-block text-xs font-medium text-blue-600 hover:underline">
              {t("Browse all schemes →", "सभी योजनाएं देखें →")}
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5 space-y-2">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>{t("Active Checklists", "सक्रिय चेकलिस्ट")}</span>
              <CheckSquare className="h-4 w-4 text-violet-600" />
            </div>
            <div className="text-2xl font-bold text-slate-900">
              {data.checklists.length}
            </div>
            <Link to="/checklists" className="text-xs font-medium text-blue-600 hover:underline">
              {t("Manage documents →", "दस्तावेज़ प्रबंधित करें →")}
            </Link>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5 space-y-2">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>{t("AI Conversations", "AI बातचीत")}</span>
              <MessageSquareText className="h-4 w-4 text-slate-600" />
            </div>
            <div className="text-2xl font-bold text-slate-900">
              {data.recent_conversations.length}
            </div>
            <Link to="/assistant" className="text-xs font-medium text-blue-600 hover:underline">
              {t("Open AI Assistant →", "AI सहायक खोलें →")}
            </Link>
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Eligible + Recommended Schemes */}
        <div className="lg:col-span-2 space-y-6">
          <Card>
            <CardContent className="p-6 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-slate-900">
                  {t("Eligible & Recommended Schemes", "पात्र एवं अनुशंसित योजनाएं")}
                </h2>
                <Link
                  to="/eligibility"
                  className="text-xs font-medium text-blue-600 hover:underline"
                >
                  {t("Re-run full check", "पुनः जांच करें")}
                </Link>
              </div>

              {data.eligible_schemes.length === 0 &&
              data.recommended_schemes.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-sm text-slate-500">
                  {t(
                    "Complete the Eligibility Checker to get personalized scheme matches.",
                    "व्यक्तिगत योजना मिलान पाने के लिए पात्रता जांच फॉर्म भरें।"
                  )}
                </div>
              ) : (
                <div className="space-y-3">
                  {[...data.eligible_schemes, ...data.recommended_schemes]
                    .slice(0, 5)
                    .map((s) => (
                      <div
                        key={s.id}
                        className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-xl border border-slate-200/80 p-4"
                      >
                        <div className="space-y-1">
                          <div className="flex items-center gap-2">
                            <Badge
                              variant={
                                s.status === "ELIGIBLE" ? "emerald" : "amber"
                              }
                            >
                              {s.status.replace("_", " ")}
                            </Badge>
                            <span className="text-xs text-slate-500">{s.category}</span>
                          </div>
                          <h3 className="text-sm font-semibold text-slate-900">
                            {language === "hi" ? s.name_hi : s.name}
                          </h3>
                          <p className="text-xs text-slate-600 line-clamp-1">
                            {language === "hi" ? s.benefits_hi : s.benefits}
                          </p>
                        </div>
                        <Link to={`/schemes/${s.id}`} className="shrink-0">
                          <Button size="sm" variant="secondary">
                            {t("View", "देखें")}
                            <ArrowRight className="h-3.5 w-3.5" />
                          </Button>
                        </Link>
                      </div>
                    ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Pending Checklists */}
          <Card>
            <CardContent className="p-6 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-slate-900">
                  {t("Pending Application Checklists", "लंबित आवेदन चेकलिस्ट")}
                </h2>
                <Link
                  to="/checklists"
                  className="text-xs font-medium text-blue-600 hover:underline"
                >
                  {t("View all", "सभी देखें")}
                </Link>
              </div>
              {data.checklists.length === 0 ? (
                <p className="text-sm text-slate-500">
                  {t(
                    "No checklists saved yet. Open any scheme to generate a personalized checklist.",
                    "अभी कोई चेकलिस्ट नहीं बनी है। किसी भी योजना पेज से चेकलिस्ट बनाएं।"
                  )}
                </p>
              ) : (
                <div className="space-y-3">
                  {data.checklists.slice(0, 3).map((cl) => (
                    <Link
                      key={cl.id}
                      to="/checklists"
                      className="block rounded-xl border border-slate-200/80 p-4 space-y-2 hover:border-slate-300 hover:bg-slate-50/60 transition-colors"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-semibold text-slate-900">
                          {language === "hi"
                            ? cl.scheme_name_hi || cl.scheme_id
                            : cl.scheme_name || cl.scheme_id}
                        </span>
                        <span className="text-xs font-semibold text-blue-700">
                          {Math.round(cl.progress)}%
                        </span>
                      </div>
                      <Progress value={cl.progress} />
                    </Link>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Right Column: Recently Viewed & Recent Chats */}
        <div className="space-y-6">
          <Card>
            <CardContent className="p-6 space-y-3">
              <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                <Clock className="h-4 w-4 text-slate-500" />
                {t("Recently Viewed Schemes", "हाल ही में देखी गई योजनाएं")}
              </h2>
              {data.recently_viewed.length === 0 ? (
                <p className="text-xs text-slate-500">
                  {t("Schemes you explore will appear here.", "आपके द्वारा देखी गई योजनाएं यहाँ दिखेंगी।")}
                </p>
              ) : (
                <div className="space-y-2">
                  {data.recently_viewed.map((rv) => (
                    <Link
                      key={rv.id}
                      to={`/schemes/${rv.id}`}
                      className="block rounded-xl border border-slate-200/80 p-3 hover:bg-slate-50 transition-colors"
                    >
                      <div className="text-xs text-slate-500">{rv.category}</div>
                      <div className="text-sm font-medium text-slate-900 line-clamp-1">
                        {language === "hi" ? rv.name_hi : rv.name}
                      </div>
                    </Link>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardContent className="p-6 space-y-3">
              <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                <MessageSquareText className="h-4 w-4 text-blue-600" />
                {t("Recent AI Conversations", "हाल की AI बातचीत")}
              </h2>
              {data.recent_conversations.length === 0 ? (
                <p className="text-xs text-slate-500">
                  {t("Start a chat in the AI Assistant.", "AI सहायक में बातचीत शुरू करें।")}
                </p>
              ) : (
                <div className="space-y-2">
                  {data.recent_conversations.map((conv) => (
                    <Link
                      key={conv.conversation_id}
                      to={`/assistant?conversation_id=${encodeURIComponent(conv.conversation_id)}`}
                      className="block rounded-xl border border-slate-200/80 p-3 hover:bg-slate-50 transition-colors"
                    >
                      <div className="text-xs font-medium text-slate-900 line-clamp-2">
                        {conv.title}
                      </div>
                      <div className="mt-1 text-[11px] text-slate-400">
                        {conv.message_count} messages
                      </div>
                    </Link>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
