import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Database,
  ExternalLink,
  History,
  MessageSquarePlus,
  Send,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { API_BASE_URL, chatApi, schemesApi } from "@/services/api";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import type {
  ChatCitation,
  ChatConversationSummary,
  ChatResponse,
  ChatSchemeCard,
  FollowUpQuestion,
  LiveGovResult,
} from "@/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";

interface MessageItem {
  id: string;
  role: "user" | "assistant";
  content: string;
  scheme_cards?: ChatSchemeCard[];
  other_opportunities?: Array<Record<string, unknown>>;
  citations?: ChatCitation[];
  followup_questions?: FollowUpQuestion[];
  live_gov_results?: LiveGovResult[];
  ai_mode?: string;
  gemini_configured?: boolean;
}

const SUGGESTED_QUESTIONS = [
  "Which government schemes are available for farmers?",
  "Meri annual income 2 lakh hai, main kaun si schemes ke liye eligible hoon?",
  "What documents are required for PMAY?",
  "How can I apply for a scholarship?",
  "Mujhe students ke liye government schemes batao.",
];

export function AssistantPage() {
  const { user, token } = useAuth();
  const { language, t } = useLanguage();
  const [searchParams] = useSearchParams();

  const [conversationId, setConversationId] = useState<string | null>(null);
  const [conversations, setConversations] = useState<ChatConversationSummary[]>([]);
  const [messages, setMessages] = useState<MessageItem[]>([]);
  const [input, setInput] = useState(searchParams.get("q") || "");
  const [sending, setSending] = useState(false);
  const [savingUrl, setSavingUrl] = useState<string | null>(null);
  const [savedSchemes, setSavedSchemes] = useState<Record<string, string>>({});
  const [geminiAvailable, setGeminiAvailable] = useState<boolean | null>(null);
  const [lastAiMode, setLastAiMode] = useState<string | null>(null);
  const [followupDraft, setFollowupDraft] = useState<Record<string, unknown>>({});
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fetch(`${API_BASE_URL}/health`)
      .then((r) => r.json())
      .then((h) => setGeminiAvailable(Boolean(h?.gemini_configured)))
      .catch(() => setGeminiAvailable(null));

    const initialConvId = searchParams.get("conversation_id");
    if (initialConvId) {
      loadConversation(initialConvId);
    }
    if (user) {
      chatApi
        .historyList()
        .then(setConversations)
        .catch(() => setConversations([]));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const loadConversation = async (convId: string) => {
    setConversationId(convId);
    try {
      const rows = await chatApi.conversationMessages(convId);
      setMessages(
        rows.map((r: any) => ({
          id: String(r.id),
          role: r.role,
          content: r.message,
          scheme_cards: r.metadata_json?.scheme_cards || [],
          citations: r.metadata_json?.citations || [],
          live_gov_results: r.metadata_json?.live_gov_results || [],
          ai_mode: r.metadata_json?.ai_mode,
        }))
      );
    } catch {
      // keep current state
    }
  };

  const startNewChat = () => {
    setConversationId(null);
    setMessages([]);
    setLastAiMode(null);
  };

  const sendMessage = async (
    textOverride?: string,
    profileOverride?: Record<string, unknown>
  ) => {
    const query = (textOverride ?? input).trim();
    if (!query || sending) return;

    setInput("");
    setSending(true);

    const userMsg: MessageItem = {
      id: `u_${Date.now()}`,
      role: "user",
      content: query,
    };
    const assistantMsgId = `a_${Date.now()}`;
    const placeholderAssistant: MessageItem = {
      id: assistantMsgId,
      role: "assistant",
      content: "",
    };
    setMessages((prev) => [...prev, userMsg, placeholderAssistant]);

    try {
      const response = await fetch(`${API_BASE_URL}/chat/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          message: query,
          conversation_id: conversationId,
          language,
          ...(profileOverride ? { profile_override: profileOverride } : {}),
        }),
      });

      if (!response.ok || !response.body) {
        const fallback = await chatApi.send({
          message: query,
          conversation_id: conversationId,
          language,
          ...(profileOverride ? { profile_override: profileOverride } : {}),
        });
        setConversationId(fallback.conversation_id);
        setLastAiMode(fallback.ai_mode);
        if (typeof fallback.gemini_configured === "boolean") {
          setGeminiAvailable(fallback.gemini_configured);
        }
        setFollowupDraft({});
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantMsgId
              ? {
                  ...m,
                  content: fallback.reply,
                  scheme_cards: fallback.scheme_cards,
                  other_opportunities: fallback.other_opportunities || [],
                  citations: fallback.citations,
                  followup_questions: fallback.followup_questions || [],
                  live_gov_results: fallback.live_gov_results || [],
                  ai_mode: fallback.ai_mode,
                  gemini_configured: fallback.gemini_configured,
                }
              : m
          )
        );
      } else {
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const events = buffer.split("\n\n");
          buffer = events.pop() || "";

          for (const evt of events) {
            if (!evt.startsWith("data: ")) continue;
            const parsed = JSON.parse(evt.slice(6));
            if (parsed.type === "token") {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantMsgId
                    ? { ...m, content: m.content + parsed.content }
                    : m
                )
              );
            } else if (parsed.type === "done") {
              const payload: ChatResponse = parsed.payload;
              setConversationId(payload.conversation_id);
              setLastAiMode(payload.ai_mode);
              if (typeof payload.gemini_configured === "boolean") {
                setGeminiAvailable(payload.gemini_configured);
              }
              setFollowupDraft({});
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantMsgId
                    ? {
                        ...m,
                        content: payload.reply,
                        scheme_cards: payload.scheme_cards,
                        other_opportunities: payload.other_opportunities || [],
                        citations: payload.citations,
                        followup_questions: payload.followup_questions || [],
                        live_gov_results: payload.live_gov_results || [],
                        ai_mode: payload.ai_mode,
                        gemini_configured: payload.gemini_configured,
                      }
                    : m
                )
              );
            }
          }
        }
      }

      if (user) {
        chatApi.historyList().then(setConversations).catch(() => {});
      }
    } catch {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantMsgId
            ? {
                ...m,
                content: t(
                  "Unable to reach the PolicyLens AI backend. Please verify the API server is running.",
                  "PolicyLens AI सर्वर से संपर्क नहीं हो पा रहा है। कृपया जांचें कि बैकएंड चल रहा है।"
                ),
              }
            : m
        )
      );
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 min-h-[75vh]">
        {/* Sidebar */}
        <aside className="lg:col-span-3 space-y-4">
          <Button
            variant="primary"
            className="w-full justify-start"
            onClick={startNewChat}
          >
            <MessageSquarePlus className="h-4 w-4" />
            {t("New Conversation", "नई बातचीत शुरू करें")}
          </Button>

          <div className="rounded-2xl border border-slate-200/80 bg-white p-4">
            <h2 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3">
              <Sparkles className="h-3.5 w-3.5 text-blue-600" />
              {t("Suggested Questions", "सुझाए गए प्रश्न")}
            </h2>
            <div className="space-y-2">
              {SUGGESTED_QUESTIONS.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => sendMessage(q)}
                  className="w-full rounded-xl border border-slate-200/80 bg-slate-50/70 px-3 py-2 text-left text-xs text-slate-700 hover:border-blue-300 hover:bg-blue-50/50 transition-colors"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>

          {user && (
            <div className="rounded-2xl border border-slate-200/80 bg-white p-4">
              <h2 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3">
                <History className="h-3.5 w-3.5" />
                {t("Recent History", "हाल की बातचीत")}
              </h2>
              {conversations.length === 0 ? (
                <p className="text-xs text-slate-400">
                  {t("No past conversations yet.", "अभी कोई पुरानी बातचीत नहीं है।")}
                </p>
              ) : (
                <div className="space-y-1.5">
                  {conversations.map((c) => (
                    <button
                      key={c.conversation_id}
                      type="button"
                      onClick={() => loadConversation(c.conversation_id)}
                      className={`w-full rounded-xl px-3 py-2 text-left text-xs transition-colors ${
                        conversationId === c.conversation_id
                          ? "bg-[#E86F1F] text-white"
                          : "text-[#4A5568] hover:bg-[#FAF8F5]"
                      }`}
                    >
                      <div className="font-medium line-clamp-1">{c.title}</div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
        </aside>

        {/* Main Chat Area */}
        <section className="lg:col-span-9 flex flex-col rounded-2xl border border-[#E5DFD5] bg-white shadow-soft overflow-hidden">
          <div className="border-b border-[#E5DFD5] px-6 py-4 flex items-center justify-between">
            <div>
              <h1 className="text-base font-bold text-[#1E242B]">
                {t("PolicyLens AI Assistant", "PolicyLens AI सहायक")}
              </h1>
              <p className="text-xs text-[#4A5568]">
                {t(
                  "LangGraph + ChromaDB RAG + Deterministic Eligibility Engine (Hindi & English)",
                  "LangGraph + ChromaDB RAG + निश्चित पात्रता इंजन (हिन्दी और अंग्रेज़ी)"
                )}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {(() => {
                const fallbackHappened =
                  lastAiMode !== null && lastAiMode !== "gemini_rag";
                const isLiveGemini =
                  Boolean(geminiAvailable) && !fallbackHappened;
                return (
                  <Badge variant={isLiveGemini ? "emerald" : "amber"}>
                    {isLiveGemini
                      ? t("Gemini AI Active", "Gemini AI सक्रिय")
                      : geminiAvailable && fallbackHappened
                      ? t("Gemini Configured (Fallback Active)", "Gemini कॉन्फ़िगर (फ़ॉलबैक सक्रिय)")
                      : t("Deterministic Engine (Gemini Key Not Set)", "निश्चित नियम इंजन (Gemini अनुपलब्ध)")}
                  </Badge>
                );
              })()}
              <Badge variant="blue">
                <ShieldCheck className="h-3.5 w-3.5" />
                {t("Grounded Sources", "सत्यापित स्रोत")}
              </Badge>
            </div>
          </div>

          <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-6 h-[56vh] min-h-[380px] sm:h-[62vh]">
            {messages.length === 0 ? (
              <div className="mx-auto max-w-lg py-12 text-center space-y-3">
                <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-50 text-blue-600">
                  <Sparkles className="h-6 w-6" />
                </div>
                <h2 className="text-lg font-semibold text-slate-900">
                  {t(
                    "Ask anything about Indian Government Schemes",
                    "भारतीय सरकारी योजनाओं के बारे में कुछ भी पूछें"
                  )}
                </h2>
                <p className="text-sm text-slate-500">
                  {t(
                    "Ask in English, Hindi, or Hinglish. Answers are retrieved from verified scheme documents and checked by our rule engine.",
                    "अंग्रेज़ी, हिन्दी या हिंग्लिश में पूछें। उत्तर सत्यापित दस्तावेज़ों और नियम इंजन पर आधारित हैं।"
                  )}
                </p>
              </div>
            ) : (
              messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex ${
                    msg.role === "user" ? "justify-end" : "justify-start"
                  }`}
                >
                  <div
                    className={`max-w-[88%] rounded-2xl px-4 py-3 text-sm ${
                      msg.role === "user"
                        ? "bg-[#E86F1F] text-white"
                        : "bg-[#FAF8F5] border border-[#E5DFD5] text-[#1E242B] space-y-4"
                    }`}
                  >
                    <div className="whitespace-pre-wrap leading-relaxed">
                      {msg.content || (
                        <span className="text-slate-400">
                          {t("Retrieving verified scheme data...", "सत्यापित योजना डेटा खोजा जा रहा है...")}
                        </span>
                      )}
                    </div>

                    {msg.scheme_cards && msg.scheme_cards.length > 0 && (
                      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 pt-2">
                        {msg.scheme_cards.map((card) => (
                          <div
                            key={card.id}
                            className="rounded-xl border border-slate-200 bg-white p-3 text-xs space-y-1.5"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-semibold text-slate-900 line-clamp-1">
                                {language === "hi" ? card.name_hi : card.name}
                              </span>
                              {card.eligibility_status && (
                                <Badge
                                  variant={
                                    card.eligibility_status === "ELIGIBLE"
                                      ? "emerald"
                                      : card.eligibility_status === "NEEDS_VERIFICATION"
                                      ? "blue"
                                      : card.eligibility_status === "POTENTIALLY_ELIGIBLE"
                                      ? "amber"
                                      : "rose"
                                  }
                                >
                                  {card.eligibility_status.replace("_", " ")}
                                </Badge>
                              )}
                            </div>
                            <p className="text-slate-600 line-clamp-2">{card.benefits}</p>
                            {typeof card.missing_count === "number" && card.missing_count > 0 && (
                              <div className="text-[11px] text-amber-700 font-medium">
                                {card.missing_count}{" "}
                                {t("missing condition(s) to confirm", "अतिरिक्त शर्तें जाँचनी बाकी")}
                              </div>
                            )}
                            {card.condition_evidence && card.condition_evidence.length > 0 ? (
                              <div className="rounded-lg bg-[#FAF8F5] border border-[#E5DFD5] p-2 text-[11px] text-[#4A5568] space-y-1">
                                <div className="font-semibold text-[#1E242B]">
                                  {t("Eligibility Evidence:", "पात्रता प्रमाण:")}
                                </div>
                                {Array.from(
                                  new Map(
                                    card.condition_evidence.map((ce) => [ce.quoted_passage.trim(), ce])
                                  ).values()
                                )
                                  .slice(0, 2)
                                  .map((ce, idx) => (
                                    <div key={`${card.id}-ce-${idx}`} className="line-clamp-2">
                                      <span className="font-medium text-[#1E242B]">
                                        {ce.document_name} (p.{ce.page_number ?? 1}):
                                      </span>{" "}
                                      "{ce.quoted_passage}"
                                    </div>
                                  ))}
                              </div>
                            ) : (
                              card.evidence &&
                              card.evidence.length > 0 && (
                                <div className="rounded-lg bg-[#FAF8F5] border border-[#E5DFD5] p-2 text-[11px] text-[#4A5568]">
                                  <span className="font-semibold text-[#1E242B]">Evidence: </span>
                                  <span className="line-clamp-2">{card.evidence[0].snippet}</span>
                                </div>
                              )
                            )}
                            <div className="flex items-center justify-between pt-1">
                              <Link
                                to={`/schemes/${card.id}`}
                                className="inline-flex items-center gap-1 font-medium text-blue-600 hover:underline"
                              >
                                {t("Details", "विवरण")}
                                <ArrowRight className="h-3 w-3" />
                              </Link>
                              <a
                                href={card.verification_portal || card.official_url}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-flex items-center gap-1 text-slate-500 hover:text-slate-800"
                              >
                                {card.verification_portal ? t("Verify Portal", "सत्यापित पोर्टल") : "Portal"}{" "}
                                <ExternalLink className="h-3 w-3" />
                              </a>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}

                    {msg.other_opportunities && msg.other_opportunities.length > 0 && (
                      <div className="rounded-2xl border border-[#E5DFD5] bg-white p-3.5 text-xs space-y-2">
                        <div className="text-[11px] font-semibold uppercase tracking-wider text-[#4A5568]">
                          {t(
                            "Other Relevant Opportunities (Employment & Skill Development)",
                            "अन्य प्रासंगिक अवसर (रोज़गार एवं कौशल विकास)"
                          )}
                        </div>
                        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                          {msg.other_opportunities.map((opp) => {
                            const oppId = String(opp.scheme_id || "");
                            const oppName = String(opp.scheme_name || oppId);
                            const oppStatus = String(opp.status || "POTENTIALLY_ELIGIBLE");
                            return (
                              <div
                                key={oppId}
                                className="rounded-xl border border-[#E5DFD5] bg-[#FAF8F5] p-2.5 flex items-center justify-between gap-2"
                              >
                                <div>
                                  <div className="font-semibold text-[#1E242B]">{oppName}</div>
                                  <div className="text-[11px] text-[#4A5568]">
                                    {t("Non-cash training & placement support", "कौशल प्रशिक्षण एवं रोज़गार सहायता")}
                                  </div>
                                </div>
                                <Link
                                  to={`/schemes/${oppId}`}
                                  className="shrink-0 text-[#E86F1F] hover:underline font-medium"
                                >
                                  {oppStatus.replace(/_/g, " ")}
                                </Link>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}

                    {msg.followup_questions && msg.followup_questions.length > 0 && (
                      <div className="rounded-2xl border border-[#F6D5BE] bg-white p-4 space-y-3 text-xs">
                        <div>
                          <div className="font-bold text-[#1E242B] text-sm">
                            {t("Eligibility Clarification Questions", "पात्रता स्पष्टीकरण प्रश्न")}
                          </div>
                          <p className="text-[#4A5568] mt-0.5">
                            {t(
                              "Answer these quick questions to turn 'Potentially Eligible' into a concrete assessment:",
                              "सटीक पात्रता जांच के लिए इन प्रश्नों के उत्तर चुनें:"
                            )}
                          </p>
                        </div>
                        <div className="space-y-3">
                          {msg.followup_questions.map((fq, qIdx) => (
                            <div key={fq.id} className="space-y-1.5">
                              <div className="font-semibold text-[#1E242B]">
                                {qIdx + 1}. {language === "hi" && fq.question_hi ? fq.question_hi : fq.question}
                              </div>
                              <div className="flex flex-wrap gap-1.5">
                                {fq.options.map((opt) => {
                                  const selected =
                                    Object.prototype.hasOwnProperty.call(followupDraft, fq.field) &&
                                    followupDraft[fq.field] === opt.value;
                                  return (
                                    <button
                                      key={opt.label}
                                      type="button"
                                      onClick={() =>
                                        setFollowupDraft((prev) => ({
                                          ...prev,
                                          [fq.field]: opt.value,
                                        }))
                                      }
                                      className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                                        selected
                                          ? "border-[#E86F1F] bg-[#E86F1F] text-white"
                                          : "border-[#E5DFD5] bg-[#FAF8F5] text-[#1E242B] hover:border-[#E86F1F]"
                                      }`}
                                    >
                                      {language === "hi" && opt.label_hi ? opt.label_hi : opt.label}
                                    </button>
                                  );
                                })}
                              </div>
                            </div>
                          ))}
                        </div>
                        <div className="flex items-center justify-between pt-1">
                          <span className="text-[11px] text-[#4A5568]">
                            Illustrative clarification only; does not replace official verification.
                          </span>
                          <Button
                            size="sm"
                            variant="accent"
                            disabled={sending || Object.keys(followupDraft).length === 0}
                            onClick={() =>
                              sendMessage(
                                t(
                                  "Submitted follow-up eligibility details.",
                                  "पात्रता स्पष्टीकरण विवरण सबमिट किए गए।"
                                ),
                                followupDraft
                              )
                            }
                          >
                            {t("Submit answers", "उत्तर जमा करें")}
                          </Button>
                        </div>
                      </div>
                    )}

                    {msg.live_gov_results && msg.live_gov_results.length > 0 && (
                      <div className="space-y-2.5 border-t border-[#E5DFD5] pt-3">
                        <div className="text-[11px] font-semibold uppercase tracking-wider text-[#138808]">
                          {t("Official .gov.in Fallback Discoveries", "आधिकारिक .gov.in पोर्टल खोज")}
                        </div>
                        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                          {msg.live_gov_results.map((hit) => {
                            const savedId = savedSchemes[hit.official_url];
                            return (
                              <div
                                key={hit.official_url}
                                className="rounded-xl border border-[#BCE3C8] bg-white p-3 text-xs space-y-2"
                              >
                                <div className="flex items-center justify-between gap-2">
                                  <span className="font-semibold text-[#138808]">{hit.domain}</span>
                                  <a
                                    href={hit.official_url}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="inline-flex items-center gap-1 text-[#E86F1F] hover:underline"
                                  >
                                    Portal <ExternalLink className="h-3 w-3" />
                                  </a>
                                </div>
                                <div className="font-bold text-[#1E242B] line-clamp-1">{hit.title}</div>
                                <p className="text-[#4A5568] line-clamp-2">{hit.snippet}</p>
                                {savedId ? (
                                  <Link
                                    to={`/schemes/${savedId}`}
                                    className="inline-flex items-center gap-1 font-semibold text-[#138808] hover:underline"
                                  >
                                    <CheckCircle2 className="h-3.5 w-3.5" />
                                    {t(`Saved as ${savedId} — Open`, `${savedId} के रूप में सहेजा गया`)}
                                  </Link>
                                ) : (
                                  <button
                                    type="button"
                                    disabled={savingUrl === hit.official_url}
                                    onClick={async () => {
                                      setSavingUrl(hit.official_url);
                                      try {
                                        const res = await schemesApi.saveOfficial({
                                          source_url: hit.official_url,
                                          raw_text: hit.raw_text_for_ingest || `${hit.title}\n${hit.snippet}`,
                                          language,
                                        });
                                        setSavedSchemes((prev) => ({
                                          ...prev,
                                          [hit.official_url]: res.scheme_id,
                                        }));
                                      } finally {
                                        setSavingUrl(null);
                                      }
                                    }}
                                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-[#E86F1F] px-3 py-1.5 font-semibold text-white hover:bg-[#CF5B10] disabled:opacity-60"
                                  >
                                    <Database className="h-3.5 w-3.5" />
                                    {savingUrl === hit.official_url
                                      ? t("Saving...", "सहेजा जा रहा है...")
                                      : t("Save to PolicyLens Database", "PolicyLens डेटाबेस में सहेजें")}
                                  </button>
                                )}
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}

                    {msg.citations && msg.citations.length > 0 && (
                      <div className="border-t border-slate-200/80 pt-2.5">
                        <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                          <BookOpen className="h-3 w-3" />
                          {t("Sources & Citations", "स्रोत और संदर्भ")}
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          {msg.citations.map((cit, i) =>
                            cit.source_url ? (
                              <a
                                key={i}
                                href={cit.source_url}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] text-slate-600 hover:border-blue-300 hover:text-blue-700"
                              >
                                <span>{cit.document_name}</span>
                                {cit.page_number ? <span>(p.{cit.page_number})</span> : null}
                              </a>
                            ) : (
                              <span
                                key={i}
                                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] text-slate-600"
                              >
                                <span>{cit.document_name}</span>
                                {cit.page_number ? <span>(p.{cit.page_number})</span> : null}
                              </span>
                            )
                          )}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              ))
            )}
            <div ref={bottomRef} />
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage();
            }}
            className="border-t border-slate-200/80 bg-slate-50/50 p-4 flex gap-2.5"
          >
            <Input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={t(
                "Ask in Hindi or English (e.g., 'What documents are required for PMAY?')...",
                "हिन्दी या अंग्रेज़ी में पूछें (जैसे 'PMAY के लिए कौन से दस्तावेज़ चाहिए?')..."
              )}
              disabled={sending}
            />
            <Button type="submit" variant="accent" disabled={sending || !input.trim()}>
              <Send className="h-4 w-4" />
              {t("Send", "भेजें")}
            </Button>
          </form>
        </section>
      </div>
    </div>
  );
}
