import React, { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Bell,
  Building2,
  CheckCircle2,
  ChevronDown,
  FileText,
  Mic,
  MicOff,
  Search,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { schemesApi } from "@/services/api";
import { useLanguage } from "@/context/LanguageContext";
import type { SchemeSummary } from "@/types";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Card, CardContent } from "@/components/ui/Card";
import { DocumentBadges, getCategoryVisual } from "@/components/SchemeCardVisuals";

const FAQS = [
  {
    q_en: "How does PolicyLens decide if I am eligible for a scheme?",
    q_hi: "PolicyLens यह कैसे तय करता है कि मैं किसी योजना के लिए पात्र हूँ या नहीं?",
    a_en: "PolicyLens uses a deterministic, rule-based eligibility engine backed by verified government thresholds stored in our database. Gemini AI explains the results in plain language without ever overriding the rule engine's decision.",
    a_hi: "PolicyLens डेटाबेस में संग्रहीत सत्यापित सरकारी नियमों पर आधारित एक निश्चित (deterministic) नियम इंजन का उपयोग करता है। Gemini AI केवल परिणामों को सरल भाषा में समझाता है, निर्णय को नहीं बदलता।",
  },
  {
    q_en: "What happens if I don't know one of the requested details?",
    q_hi: "यदि मुझे मांगी गई कोई जानकारी पता न हो तो क्या होगा?",
    a_en: "Missing information never automatically disqualifies you. PolicyLens categorizes such schemes under 'Potentially Eligible / More Information Required' and clearly lists what needs verification.",
    a_hi: "अधूरी जानकारी के कारण आपको अयोग्य नहीं माना जाता। PolicyLens ऐसी योजनाओं को 'संभावित पात्र / अतिरिक्त जानकारी आवश्यक' श्रेणी में दिखाता है।",
  },
  {
    q_en: "Can I add newly announced Central or State government schemes?",
    q_hi: "क्या मैं नई घोषित केंद्रीय या राज्य योजनाएं जोड़ सकता हूँ?",
    a_en: "Yes! Open 'Add / Sync Scheme' in the sidebar to paste a government portal URL, press release text, or upload a scheme PDF. PolicyLens extracts eligibility rules into the engine and indexes the text for the AI Assistant immediately.",
    a_hi: "हाँ! साइडबार में 'नई योजना जोड़ें' खोलें और सरकारी पोर्टल URL, प्रेस विज्ञप्ति या PDF अपलोड करें। PolicyLens तुरंत पात्रता नियम और AI ज्ञान आधार अपडेट कर देता है।",
  },
  {
    q_en: "Does PolicyLens submit applications on my behalf?",
    q_hi: "क्या PolicyLens मेरी ओर से आवेदन जमा करता है?",
    a_en: "No. PolicyLens prepares your personalized document checklist and directs you to the official government portal (such as pmkisan.gov.in, pmjay.gov.in, or scholarships.gov.in) to apply safely.",
    a_hi: "नहीं। PolicyLens आपकी व्यक्तिगत दस्तावेज़ चेकलिस्ट तैयार करता है और आपको सुरक्षित आवेदन के लिए आधिकारिक सरकारी पोर्टल पर ले जाता है।",
  },
];

const CATEGORY_CARDS = [
  {
    key: "Agriculture",
    title: "Agriculture",
    title_hi: "कृषि एवं किसान",
    sub: "Income support & farming",
    image: "/images/categories/agriculture.jpg",
  },
  {
    key: "Healthcare",
    title: "Healthcare",
    title_hi: "स्वास्थ्य बीमा",
    sub: "Cashless hospital cover",
    image: "/images/categories/healthcare.jpg",
  },
  {
    key: "Education",
    title: "Education & Scholarships",
    title_hi: "शिक्षा एवं छात्रवृत्ति",
    sub: "College & merit grants",
    image: "/images/categories/education.jpg",
  },
  {
    key: "Housing",
    title: "Housing",
    title_hi: "आवास सहायता",
    sub: "Urban & rural pucca homes",
    image: "/images/categories/housing.jpg",
  },
  {
    key: "Women & Child",
    title: "Women & Child",
    title_hi: "महिला एवं बाल विकास",
    sub: "Girl child & family savings",
    image: "/images/categories/women_child.jpg",
  },
  {
    key: "MSME",
    title: "MSME & Startups",
    title_hi: "एमएसएमई एवं स्टार्टअप",
    sub: "Loans, artisans & businesses",
    image: "/images/categories/social_security.jpg",
  },
  {
    key: "Social Security",
    title: "Social Security & Pensions",
    title_hi: "सामाजिक सुरक्षा एवं पेंशन",
    sub: "Insurance & old-age support",
    image: "/images/categories/social_security.jpg",
  },
  {
    key: "Skills",
    title: "Skills & Employment",
    title_hi: "कौशल एवं रोजगार",
    sub: "Youth training & livelihoods",
    image: "/images/categories/education.jpg",
  },
];

export function LandingPage() {
  const { language, currentLanguageMeta, t } = useLanguage();
  const navigate = useNavigate();
  const location = useLocation();
  const [quickQuery, setQuickQuery] = useState("");
  const [listening, setListening] = useState(false);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [allSchemes, setAllSchemes] = useState<SchemeSummary[]>([]);
  const [loadingSchemes, setLoadingSchemes] = useState(true);
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  useEffect(() => {
    setLoadingSchemes(true);
    schemesApi
      .list({ lang: language })
      .then((res) => setAllSchemes(res.schemes))
      .catch(() => setAllSchemes([]))
      .finally(() => setLoadingSchemes(false));
  }, [language]);

  useEffect(() => {
    if (location.hash) {
      const target = document.getElementById(location.hash.slice(1));
      if (target) target.scrollIntoView({ behavior: "smooth" });
    }
  }, [location.hash]);

  const featured = allSchemes.filter((s) => s.is_featured).slice(0, 4);
  const displayFeatured = featured.length > 0 ? featured : allSchemes.slice(0, 4);

  const countForCategory = (catKey: string) => {
    if (catKey === "Urban Livelihood") {
      return allSchemes.filter(
        (s) => s.category === "Urban Livelihood" || s.category === "Pension & Social Security"
      ).length;
    }
    return allSchemes.filter((s) => s.category === catKey).length;
  };

  const handleQuickSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = quickQuery.trim();
    if (!trimmed) {
      navigate("/eligibility");
      return;
    }
    navigate(`/schemes?q=${encodeURIComponent(trimmed)}`);
  };

  const handleVoiceSearch = () => {
    setVoiceError(null);
    const SpeechRec =
      (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      setVoiceError(
        t(
          "Voice search is not supported in this browser. Try Chrome or Edge.",
          "इस ब्राउज़र में वॉइस सर्च समर्थित नहीं है। कृपया Chrome या Edge का उपयोग करें।"
        )
      );
      return;
    }
    const recognition = new SpeechRec();
    recognition.lang = currentLanguageMeta.speechLocale;
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    setListening(true);
    recognition.onresult = (event: any) => {
      const transcript = event?.results?.[0]?.[0]?.transcript || "";
      if (transcript) setQuickQuery(transcript);
      setListening(false);
    };
    recognition.onerror = () => {
      setListening(false);
      setVoiceError(
        t(
          "Could not capture voice input. Please check microphone permissions.",
          "आवाज़ दर्ज नहीं हो सकी। कृपया माइक्रोफ़ोन अनुमति जांचें।"
        )
      );
    };
    recognition.onend = () => setListening(false);
    recognition.start();
  };

  return (
    <div className="bg-[#FAF8F5]">
      {/* Hero Banner with Warm Saffron-to-Ivory Gradient + Uncropped Navy Ashoka Chakra Watermark */}
      <section className="hero-civic-bg relative overflow-hidden border-b border-[#E5DFD5]">
        <div className="relative mx-auto max-w-6xl px-4 py-14 sm:px-6 lg:px-8 lg:py-20">
          <div className="mx-auto max-w-3xl text-center">
            {/* Top Verified Badge sits cleanly above the Chakra & Headline */}
            <div className="relative z-10 mb-6 flex justify-center">
              <Badge variant="emerald" className="px-3.5 py-1 text-xs font-semibold shadow-soft">
                <ShieldCheck className="h-3.5 w-3.5 text-[#138808]" />
                {t("Verified Catalog • Central & State Welfare", "सत्यापित सूची • केंद्रीय एवं राज्य कल्याण")}
              </Badge>
            </div>

            {/* Centered Hero Heading with Uncropped 24-Spoke Navy Ashoka Chakra Behind */}
            <div className="relative py-6 sm:py-8">
              <svg
                aria-hidden="true"
                viewBox="0 0 220 220"
                className="pointer-events-none absolute left-1/2 top-1/2 z-0 h-64 w-64 sm:h-72 sm:w-72 -translate-x-1/2 -translate-y-1/2 text-[#000080] opacity-[0.09]"
                fill="none"
                stroke="currentColor"
              >
                <circle cx="110" cy="110" r="96" strokeWidth="3" />
                <circle cx="110" cy="110" r="88" strokeWidth="1" />
                <circle cx="110" cy="110" r="18" strokeWidth="2.5" />
                <circle cx="110" cy="110" r="6" fill="currentColor" />
                {Array.from({ length: 24 }).map((_, idx) => {
                  const angle = (idx * 15 * Math.PI) / 180;
                  const x1 = 110 + 18 * Math.cos(angle);
                  const y1 = 110 + 18 * Math.sin(angle);
                  const x2 = 110 + 88 * Math.cos(angle);
                  const y2 = 110 + 88 * Math.sin(angle);
                  const dotAngle = ((idx * 15 + 7.5) * Math.PI) / 180;
                  const dx = 110 + 92 * Math.cos(dotAngle);
                  const dy = 110 + 92 * Math.sin(dotAngle);
                  return (
                    <g key={idx}>
                      <line x1={x1} y1={y1} x2={x2} y2={y2} strokeWidth="2" />
                      <circle cx={dx} cy={dy} r="1.8" fill="currentColor" stroke="none" />
                    </g>
                  );
                })}
              </svg>

              <h1 className="relative z-10 text-4xl font-bold tracking-tight text-[#1E242B] sm:text-5xl lg:text-[3.35rem] lg:leading-[1.12]">
                {t("Empowering Every Indian with", "हर भारतीय का सशक्तिकरण,")}
                <span className="mt-1.5 block text-[#E86F1F]">
                  {t("AI-Guided Welfare", "AI-निर्देशित जनकल्याण")}
                </span>
              </h1>
            </div>

            <p className="relative z-10 mt-3 text-base sm:text-lg leading-relaxed text-[#4A5568]">
              {t(
                "Your personalized assistant for finding and applying to Central and State government schemes effortlessly. Simple, accessible, and trust-driven.",
                "केंद्रीय और राज्य सरकारी योजनाओं को आसानी से खोजने और आवेदन करने के लिए आपका व्यक्तिगत सहायक। सरल, सुलभ और विश्वसनीय।"
              )}
            </p>

            <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
              <Button
                size="lg"
                variant="accent"
                onClick={() => navigate("/eligibility")}
                className="w-full sm:w-auto"
              >
                {t("Start Checking Eligibility", "पात्रता जांच शुरू करें")}
                <ArrowRight className="h-4 w-4" />
              </Button>
              <Button
                size="lg"
                variant="secondary"
                onClick={() => navigate("/schemes")}
                className="w-full sm:w-auto"
              >
                {t("Explore Schemes", "योजनाएं खोजें")}
              </Button>
            </div>

            {/* Interactive Search + Voice Microphone */}
            <form onSubmit={handleQuickSearch} className="mt-9 mx-auto max-w-2xl">
              <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2 rounded-full border border-[#E5DFD5] bg-white p-2 shadow-card focus-within:border-[#E86F1F] focus-within:ring-4 focus-within:ring-[#E86F1F]/15 transition-all">
                <div className="flex flex-1 items-center gap-2.5 px-3 min-w-0">
                  <Search className="h-4 w-4 text-[#8A94A3] shrink-0" />
                  <input
                    type="text"
                    aria-label={t("Search government schemes", "सरकारी योजनाएं खोजें")}
                    value={quickQuery}
                    onChange={(e) => setQuickQuery(e.target.value)}
                    placeholder={t(
                      "Search schemes or ask in your language (e.g. 'farmer', 'scholarship', 'PM-JAY')...",
                      "अपनी भाषा में खोजें (जैसे 'किसान', 'छात्रवृत्ति', 'आयुष्मान')..."
                    )}
                    className="w-full min-w-0 bg-transparent py-1.5 text-sm text-[#1E242B] placeholder:text-[#8A94A3] focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={handleVoiceSearch}
                    title={`Voice search (${currentLanguageMeta.native})`}
                    aria-label="Voice search"
                    className={`inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full transition-colors ${
                      listening
                        ? "bg-[#FFF3EA] text-[#E86F1F] animate-pulse"
                        : "text-[#4A5568] hover:bg-[#F3EFEA]"
                    }`}
                  >
                    {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                  </button>
                </div>
                <div className="flex items-center gap-1.5 shrink-0">
                  <Button type="submit" variant="accent" size="md" className="flex-1 sm:flex-none">
                    {t("Find Schemes", "खोजें")}
                  </Button>
                  <Button
                    type="button"
                    variant="primary"
                    size="md"
                    onClick={() =>
                      navigate(
                        quickQuery.trim()
                          ? `/assistant?q=${encodeURIComponent(quickQuery.trim())}`
                          : "/assistant"
                      )
                    }
                    className="flex-1 sm:flex-none"
                  >
                    {t("Ask AI", "AI से पूछें")}
                  </Button>
                </div>
              </div>
              {voiceError && (
                <p className="mt-2 text-xs text-rose-700">{voiceError}</p>
              )}
              <div className="mt-3 flex flex-wrap items-center justify-center gap-2 text-xs text-[#4A5568]">
                <Badge variant="emerald">
                  <ShieldCheck className="h-3 w-3" />
                  {t(
                    `${allSchemes.length || 7} Verified Schemes • Deterministic Rule Engine • 13 Indian Languages`,
                    `${allSchemes.length || 7} सत्यापित योजनाएं • निश्चित नियम इंजन • 13 भारतीय भाषाएं`
                  )}
                </Badge>
              </div>
            </form>
          </div>

          {/* 4 Action Cards Matching Reference Screenshot */}
          <div className="mt-12 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              {
                to: "/eligibility",
                icon: ShieldCheck,
                iconBg: "bg-[#EEF2F6] text-[#1E242B]",
                title: t("Check Eligibility", "पात्रता जांचें"),
                desc: t(
                  "Find out which government schemes you qualify for with explainable rules.",
                  "निश्चित नियमों के साथ जानें कि आप किन योजनाओं के लिए पात्र हैं।"
                ),
              },
              {
                to: "/schemes",
                icon: Search,
                iconBg: "bg-[#FFF3EA] text-[#E86F1F]",
                title: t("Explore Schemes", "योजनाएं खोजें"),
                desc: t(
                  "Browse Central & State welfare benefits filtered by category and occupation.",
                  "श्रेणी और व्यवसाय के अनुसार केंद्रीय व राज्य योजनाओं को खोजें।"
                ),
              },
              {
                to: "/checklists",
                icon: FileText,
                iconBg: "bg-[#EAF7EE] text-[#138808]",
                title: t("Manage Documents", "दस्तावेज़ चेकलिस्ट"),
                desc: t(
                  "Generate scheme-specific checklists and track document readiness.",
                  "प्रत्येक योजना के लिए सत्यापित दस्तावेज़ चेकलिस्ट तैयार करें।"
                ),
              },
              {
                to: "/sync-scheme",
                icon: Bell,
                iconBg: "bg-[#FFF8E6] text-[#CF5B10]",
                title: t("Sync New Schemes", "नई योजना जोड़ें"),
                desc: t(
                  "Paste any new government circular URL or PDF to index it live.",
                  "नए सरकारी परिपत्र या PDF को तुरंत इंजन और AI में जोड़ें।"
                ),
              },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  className="group rounded-2xl border border-[#E5DFD5] bg-white p-6 shadow-soft hover:border-[#D4CBBF] hover:shadow-card hover:-translate-y-0.5 transition-all"
                >
                  <div
                    className={`mb-4 flex h-11 w-11 items-center justify-center rounded-xl ${item.iconBg}`}
                  >
                    <Icon className="h-5 w-5" />
                  </div>
                  <h2 className="text-base font-bold text-[#1E242B] group-hover:text-[#E86F1F] transition-colors">
                    {item.title}
                  </h2>
                  <p className="mt-2 text-xs leading-relaxed text-[#4A5568]">
                    {item.desc}
                  </p>
                  <div className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-[#1E242B] group-hover:text-[#E86F1F]">
                    {t("Learn more", "अधिक जानें")}
                    <ArrowRight className="h-3.5 w-3.5" />
                  </div>
                </Link>
              );
            })}
          </div>
        </div>
      </section>

      {/* Visual Citizen Category Cards */}
      <section className="mx-auto max-w-6xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between mb-7">
          <div>
            <span className="text-xs font-semibold uppercase tracking-wider text-[#138808]">
              {t("Browse by Sector", "क्षेत्र के अनुसार खोजें")}
            </span>
            <h2 className="mt-1 text-2xl font-bold tracking-tight text-[#1E242B]">
              {t("Welfare Categories Across India", "भारत भर की प्रमुख कल्याण श्रेणियां")}
            </h2>
          </div>
          <Link
            to="/schemes"
            className="inline-flex items-center gap-1 text-sm font-semibold text-[#E86F1F] hover:text-[#CF5B10]"
          >
            {t("All Categories", "सभी श्रेणियां")}
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {CATEGORY_CARDS.map((cat) => {
            const count = countForCategory(cat.key);
            return (
              <button
                key={cat.key}
                type="button"
                onClick={() => navigate(`/schemes?category=${encodeURIComponent(cat.key)}`)}
                className="group relative overflow-hidden rounded-2xl border border-[#E5DFD5] bg-white text-left shadow-soft hover:border-[#E86F1F]/50 hover:shadow-card hover:-translate-y-0.5 transition-all"
              >
                <div className="relative h-32 w-full overflow-hidden">
                  <img
                    src={cat.image}
                    alt={cat.title}
                    className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                  />
                  <div className="absolute inset-0 bg-gradient-to-t from-[#1E242B]/80 via-[#1E242B]/25 to-transparent" />
                  <div className="absolute bottom-3 left-4 right-4 flex items-end justify-between gap-2 text-white">
                    <div>
                      <div className="text-sm font-bold">
                        {language === "hi" ? cat.title_hi : cat.title}
                      </div>
                      <div className="text-[11px] text-white/85">{cat.sub}</div>
                    </div>
                    <span className="rounded-full bg-white/95 px-2.5 py-0.5 text-[11px] font-semibold text-[#0F5132]">
                      {count} {count === 1 ? "Scheme" : "Schemes"}
                    </span>
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      </section>

      {/* Featured Government Schemes */}
      <section className="border-y border-[#E5DFD5] bg-[#F3EFEA]/70 py-14">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between mb-8">
            <div>
              <span className="text-xs font-semibold uppercase tracking-wider text-[#E86F1F]">
                {t("Verified Portal Highlights", "सत्यापित योजनाएं")}
              </span>
              <h2 className="mt-1 text-2xl font-bold tracking-tight text-[#1E242B] sm:text-3xl">
                {t("Featured Government Schemes", "प्रमुख सरकारी योजनाएं")}
              </h2>
            </div>
            <Link
              to="/schemes"
              className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#E86F1F] hover:text-[#CF5B10]"
            >
              {t("View all schemes", "सभी योजनाएं देखें")}
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
            {loadingSchemes ? (
              [1, 2, 3, 4].map((n) => (
                <div
                  key={n}
                  className="h-64 animate-pulse rounded-2xl border border-[#E5DFD5] bg-white"
                />
              ))
            ) : displayFeatured.length === 0 ? (
              <Card className="md:col-span-2">
                <CardContent className="p-8 text-center text-sm text-[#4A5568]">
                  {t(
                    "Featured schemes will appear once the backend API is reachable.",
                    "बैकएंड API से जुड़ने के बाद प्रमुख योजनाएं यहाँ दिखाई देंगी।"
                  )}
                </CardContent>
              </Card>
            ) : (
              displayFeatured.map((scheme) => {
                const { image, Icon, accentClass } = getCategoryVisual(scheme.category);
                return (
                  <Card
                    key={scheme.id}
                    className="group overflow-hidden hover:border-[#D4CBBF] hover:shadow-card hover:-translate-y-0.5 flex flex-col justify-between"
                  >
                    <div className="relative h-36 w-full overflow-hidden bg-[#F3EFEA]">
                      <img
                        src={image}
                        alt={scheme.category}
                        className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                      />
                      <div className="absolute inset-0 bg-gradient-to-t from-[#1E242B]/80 via-[#1E242B]/20 to-transparent" />
                      <div className="absolute bottom-3 left-4 right-4 flex items-center justify-between gap-2">
                        <span className="inline-flex items-center gap-1.5 rounded-full bg-white/95 px-2.5 py-1 text-xs font-semibold text-[#1E242B] shadow-sm">
                          <Icon className={`h-3.5 w-3.5 ${accentClass}`} />
                          {scheme.category}
                        </span>
                        <Badge variant="emerald">
                          <CheckCircle2 className="h-3 w-3" />
                          {t("Central Scheme", "केंद्रीय योजना")}
                        </Badge>
                      </div>
                    </div>

                    <CardContent className="p-6 flex-1 flex flex-col justify-between space-y-4">
                      <div>
                        <div className="mb-2 flex items-center gap-2 text-xs text-[#4A5568]">
                          <Building2 className="h-3.5 w-3.5 text-[#E86F1F] shrink-0" />
                          <span className="line-clamp-1 font-medium">{scheme.department}</span>
                        </div>
                        <h3 className="text-lg font-bold text-[#1E242B] group-hover:text-[#E86F1F] transition-colors">
                          {language === "hi" ? scheme.name_hi : scheme.name}
                        </h3>
                        <p className="mt-1.5 text-sm leading-relaxed text-[#4A5568]">
                          {language === "hi"
                            ? scheme.short_description_hi
                            : scheme.short_description}
                        </p>
                      </div>

                      <div className="space-y-3">
                        <div className="rounded-xl border border-[#BCE3C8] bg-[#EAF7EE] px-3 py-2 text-xs font-medium text-[#0F5132]">
                          {language === "hi" ? scheme.benefits_hi : scheme.benefits}
                        </div>

                        <DocumentBadges documents={scheme.required_documents} />

                        <div className="pt-2 border-t border-[#E5DFD5] flex flex-wrap items-center justify-between gap-2">
                          <Link to={`/eligibility?scheme=${scheme.id}`}>
                            <Button size="sm" variant="accent">
                              <Sparkles className="h-3.5 w-3.5" />
                              {t("Check Eligibility", "पात्रता जांचें")}
                            </Button>
                          </Link>
                          <Link
                            to={`/schemes/${scheme.id}`}
                            className="inline-flex items-center gap-1 text-xs font-semibold text-[#1E242B] hover:text-[#E86F1F]"
                          >
                            {t("View Details", "विवरण देखें")}
                            <ArrowRight className="h-3.5 w-3.5" />
                          </Link>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                );
              })
            )}
          </div>
        </div>
      </section>

      {/* FAQ Section */}
      <section className="mx-auto max-w-4xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="text-center mb-8">
          <h2 className="text-2xl font-bold tracking-tight text-[#1E242B]">
            {t("Frequently Asked Questions", "अक्सर पूछे जाने वाले प्रश्न")}
          </h2>
        </div>
        <div className="space-y-3">
          {FAQS.map((faq, idx) => {
            const isOpen = openFaq === idx;
            return (
              <div
                key={idx}
                className="rounded-2xl border border-[#E5DFD5] bg-white overflow-hidden"
              >
                <button
                  type="button"
                  onClick={() => setOpenFaq(isOpen ? null : idx)}
                  className="flex w-full items-center justify-between px-6 py-4 text-left text-sm font-semibold text-[#1E242B] hover:bg-[#FAF8F5]"
                >
                  <span>{language === "hi" ? faq.q_hi : faq.q_en}</span>
                  <ChevronDown
                    className={`h-4 w-4 text-[#4A5568] transition-transform ${
                      isOpen ? "rotate-180" : ""
                    }`}
                  />
                </button>
                {isOpen && (
                  <div className="border-t border-[#E5DFD5] px-6 py-4 text-sm leading-relaxed text-[#4A5568]">
                    {language === "hi" ? faq.a_hi : faq.a_en}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
