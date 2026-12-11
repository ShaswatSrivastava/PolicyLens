import React, { createContext, useContext, useState } from "react";
import type { Language } from "@/types";

export interface SupportedLanguageMeta {
  code: Language;
  name: string;
  native: string;
  speechLocale: string;
}

export const SUPPORTED_LANGUAGES: SupportedLanguageMeta[] = [
  { code: "en", name: "English", native: "English", speechLocale: "en-IN" },
  { code: "hi", name: "Hindi", native: "हिन्दी", speechLocale: "hi-IN" },
  { code: "bn", name: "Bengali", native: "বাংলা", speechLocale: "bn-IN" },
  { code: "te", name: "Telugu", native: "తెలుగు", speechLocale: "te-IN" },
  { code: "mr", name: "Marathi", native: "मराठी", speechLocale: "mr-IN" },
  { code: "ta", name: "Tamil", native: "தமிழ்", speechLocale: "ta-IN" },
  { code: "gu", name: "Gujarati", native: "ગુજરાતી", speechLocale: "gu-IN" },
  { code: "kn", name: "Kannada", native: "ಕನ್ನಡ", speechLocale: "kn-IN" },
  { code: "ml", name: "Malayalam", native: "മലയാളം", speechLocale: "ml-IN" },
  { code: "pa", name: "Punjabi", native: "ਪੰਜਾਬੀ", speechLocale: "pa-IN" },
  { code: "or", name: "Odia", native: "ଓଡ଼ିଆ", speechLocale: "or-IN" },
  { code: "as", name: "Assamese", native: "অসমীয়া", speechLocale: "as-IN" },
  { code: "ur", name: "Urdu", native: "اردو", speechLocale: "ur-IN" },
];

const UI_PHRASES: Record<string, Partial<Record<Language, string>>> = {
  "Home": { hi: "होम", bn: "হোম", te: "హోమ్", mr: "मुख्यपृष्ठ", ta: "முகப்பு", gu: "હોમ", kn: "ಮುಖಪುಟ", ml: "ഹോം", pa: "ਮੁੱਖ ਪੰਨਾ", or: "ହୋମ୍", as: "হোম", ur: "ہوم" },
  "Explore Schemes": { hi: "योजनाएं खोजें", bn: "প্রকল্প খুঁজুন", te: "పథకాలను చూడండి", mr: "योजना शोधा", ta: "திட்டங்களைத் தேடு", gu: "યોજનાઓ શોધો", kn: "ಯೋಜನೆಗಳನ್ನು ಹುಡುಕಿ", ml: "പദ്ധതികൾ കാണുക", pa: "ਸਕੀਮਾਂ ਦੇਖੋ", or: "ଯୋଜନା ଖୋଜନ୍ତୁ", as: "আঁচনি চাওক", ur: "اسکیمیں دیکھیں" },
  "Eligibility Checker": { hi: "पात्रता जांच", bn: "যোগ্যতা যাচাই", te: "అర్హత తనిఖీ", mr: "पात्रता तपासणी", ta: "தகுதி சரிபார்ப்பு", gu: "પાત્રતા તપાસ", kn: "ಅರ್ಹತೆ ಪರಿಶೀಲನೆ", ml: "യോഗ്യതാ പരിശോധന", pa: "ਯੋਗਤਾ ਜਾਂਚ", or: "ଯୋଗ୍ୟତା ଯାଞ୍ଚ", as: "যোগ্যতা পৰীক্ষা", ur: "اہلیت کی جانچ" },
  "AI Assistant": { hi: "AI सहायक", bn: "AI সহায়ক", te: "AI సహాయకుడు", mr: "AI सहाय्यक", ta: "AI உதவியாளர்", gu: "AI સહાયક", kn: "AI ಸಹಾಯಕ", ml: "AI സഹായി", pa: "AI ਸਹਾਇਕ", or: "AI ସହାୟକ", as: "AI সহায়ক", ur: "AI اسسٹنٹ" },
  "Check My Eligibility": { hi: "मेरी पात्रता जांचें", bn: "আমার যোগ্যতা যাচাই করুন", te: "నా అర్హతను తనిఖీ చేయండి", mr: "माझी पात्रता तपासा", ta: "என் தகுதியைச் சரிபார்க்கவும்", gu: "મારી પાત્રતા તપાસો", kn: "ನನ್ನ ಅರ್ಹತೆ ಪರಿಶೀಲಿಸಿ", ml: "എന്റെ യോഗ്യത പരിശോധിക്കുക", pa: "ਮੇਰੀ ਯੋਗਤਾ ਜਾਂਚੋ", or: "ମୋର ଯୋଗ୍ୟତା ଯାଞ୍ଚ କରନ୍ତୁ", as: "মোৰ যোগ্যতা চাওক", ur: "میری اہلیت چیک کریں" },
  "Start Checking Eligibility": { hi: "पात्रता जांच शुरू करें", bn: "যোগ্যতা যাচাই শুরু করুন", te: "అర్హత తనిఖీ ప్రారంభించండి", mr: "पात्रता तपासणी सुरू करा", ta: "தகுதி சரிபார்ப்பைத் தொடங்குங்கள்", gu: "પાત્રતા તપાસ શરૂ કરો", kn: "ಅರ್ಹತೆ ಪರಿಶೀಲನೆ ಪ್ರಾರಂಭಿಸಿ", ml: "യോഗ്യതാ പരിശോധന തുടങ്ങുക", pa: "ਯੋਗਤਾ ਜਾਂਚ ਸ਼ੁਰੂ ਕਰੋ", or: "ଯୋଗ୍ୟତା ଯାଞ୍ଚ ଆରମ୍ଭ କରନ୍ତୁ", as: "যোগ্যতা পৰীক্ষা আৰম্ভ কৰক", ur: "اہلیت کی جانچ شروع کریں" },
  "Empowering Every Indian with": { hi: "हर भारतीय का सशक्तिकरण,", bn: "প্রতিটি ভারতীয়ের ক্ষমতায়ন,", te: "ప్రతి భారతీయుడికి సాధికారత,", mr: "प्रत्येक भारतीयाचे सक्षमीकरण,", ta: "ஒவ்வொரு இந்தியருக்கும் அதிகாரம்,", gu: "દરેક ભારતીયનું સશક્તિકरण,", kn: "ಪ್ರತಿ ಭಾರತೀಯನ ಸಬಲೀಕರಣ,", ml: "ഓരോ ഇന്ത്യക്കാരനെയും ശാക്തീകരിക്കുന്നു,", pa: "ਹਰ ਭਾਰਤੀ ਦਾ ਸਸ਼ਕਤੀਕਰਨ,", or: "ପ୍ରତ୍ୟେକ ଭାରତୀୟଙ୍କ ସଶକ୍ତିକରଣ,", as: "প্ৰতিজন ভাৰতীয়ৰ সবলীকৰণ,", ur: "ہر ہندوستانی کی بااختیاری،" },
  "AI-Guided Welfare": { hi: "AI-निर्देशित जनकल्याण", bn: "AI-নির্দেশিত জনকল্যাণ", te: "AI-మార్గదర్శి సంక్షేమం", mr: "AI-मार्गदर्शित जनकल्याण", ta: "AI-வழிகாட்டும் நலத்திட்டம்", gu: "AI-માર્ગદર્શિત જનકલ્યાણ", kn: "AI-ಮಾರ್ಗದರ್ಶಿತ ಕಲ್ಯಾಣ", ml: "AI-മാർഗ്ഗനിർദ്ദേശിത ക്ഷേമം", pa: "AI-ਨਿਰਦੇਸ਼ਿਤ ਭਲਾਈ", or: "AI-ନିର୍ଦ୍ଦେଶିତ ଜନକଲ୍ୟାଣ", as: "AI-নিৰ্দেশিত জনকল্যাণ", ur: "AI رہنمائی میں فلاح و بہبود" },
};

interface LanguageContextValue {
  language: Language;
  setLanguage: (lang: Language) => void;
  toggleLanguage: () => void;
  currentLanguageMeta: SupportedLanguageMeta;
  t: (en: string, hi?: string) => string;
}

const LanguageContext = createContext<LanguageContextValue | undefined>(undefined);

const VALID_CODES = new Set<string>(SUPPORTED_LANGUAGES.map((l) => l.code));

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [language, setLanguageState] = useState<Language>(() => {
    const saved = localStorage.getItem("policylens_lang") || "en";
    return (VALID_CODES.has(saved) ? saved : "en") as Language;
  });

  const setLanguage = (lang: Language) => {
    localStorage.setItem("policylens_lang", lang);
    setLanguageState(lang);
  };

  const toggleLanguage = () => {
    setLanguage(language === "en" ? "hi" : "en");
  };

  const currentLanguageMeta =
    SUPPORTED_LANGUAGES.find((l) => l.code === language) || SUPPORTED_LANGUAGES[0];

  const t = (en: string, hi?: string) => {
    if (language === "en") return en;
    if (language === "hi" && hi) return hi;
    const mapped = UI_PHRASES[en]?.[language];
    if (mapped) return mapped;
    return en;
  };

  return (
    <LanguageContext.Provider
      value={{ language, setLanguage, toggleLanguage, currentLanguageMeta, t }}
    >
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage() {
  const ctx = useContext(LanguageContext);
  if (!ctx) throw new Error("useLanguage must be used inside LanguageProvider");
  return ctx;
}
