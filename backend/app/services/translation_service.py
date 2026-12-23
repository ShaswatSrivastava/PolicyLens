"""All-India multilingual translation & SQLite/PostgreSQL scheme translation cache."""

import logging
from typing import Any, Dict, Optional

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.scheme import Scheme, SchemeTranslation

logger = logging.getLogger(__name__)

SUPPORTED_LANGUAGES: Dict[str, Dict[str, str]] = {
    "en": {"name": "English", "native": "English", "speech": "en-IN"},
    "hi": {"name": "Hindi", "native": "हिन्दी", "speech": "hi-IN"},
    "bn": {"name": "Bengali", "native": "বাংলা", "speech": "bn-IN"},
    "te": {"name": "Telugu", "native": "తెలుగు", "speech": "te-IN"},
    "mr": {"name": "Marathi", "native": "मराठी", "speech": "mr-IN"},
    "ta": {"name": "Tamil", "native": "தமிழ்", "speech": "ta-IN"},
    "gu": {"name": "Gujarati", "native": "ગુજરાતી", "speech": "gu-IN"},
    "kn": {"name": "Kannada", "native": "ಕನ್ನಡ", "speech": "kn-IN"},
    "ml": {"name": "Malayalam", "native": "മലയാളം", "speech": "ml-IN"},
    "pa": {"name": "Punjabi", "native": "ਪੰਜਾਬੀ", "speech": "pa-IN"},
    "or": {"name": "Odia", "native": "ଓଡ଼ିଆ", "speech": "or-IN"},
    "as": {"name": "Assamese", "native": "অসমীয়া", "speech": "as-IN"},
    "ur": {"name": "Urdu", "native": "اردو", "speech": "ur-IN"},
}

NATIVE_DISCLAIMERS: Dict[str, str] = {
    "en": "Preliminary eligibility assessment only. Final approval is subject to official document verification and government portal confirmation.",
    "hi": "यह केवल प्रारंभिक पात्रता आकलन है। अंतिम स्वीकृति आधिकारिक दस्तावेज़ सत्यापन और सरकारी पोर्टल की पुष्टि के अधीन है।",
    "bn": "এটি শুধুমাত্র প্রাথমিক যোগ্যতা মূল্যায়ন। চূড়ান্ত অনুমোদন সরকারি নথি যাচাই এবং অফিসিয়াল পোর্টাল নিশ্চিতকরণের সাপেক্ষে।",
    "te": "ఇది ప్రాథమిక అర్హత అంచనా మాత్రమే. తుది ఆమోదం అధికారిక పత్రాల పరిశీలన మరియు ప్రభుత్వ పోర్టల్ నిర్ధారణకు లోబడి ఉంటుంది.",
    "mr": "हे केवळ प्राथमिक पात्रता मूल्यांकन आहे. अंतिम मंजुरी अधिकृत कागदपत्र पडताळणी आणि सरकारी पोर्टल पुष्टीच्या अधीन आहे.",
    "ta": "இது ஆரம்பகட்ட தகுதி மதிப்பீடு மட்டுமே. இறுதி ஒப்புதல் அதிகாரப்பூர்வ ஆவண சரிபார்ப்பு மற்றும் அரசு இணையதள உறுதிப்படுத்தலுக்கு உட்பட்டது.",
    "gu": "આ માત્ર પ્રારંભિક પાત્રતા મૂલ્યાંકન છે. અંજિમ મંજૂરી સત્તાવાર દસ્તાવેજ ચકાસણી અને સરકારી પોર્ટલની પુષ્ટિ પર આધારિત છે.",
    "kn": "ಇದು ಪ್ರಾಥಮಿಕ ಅರ್ಹತಾ ಮೌಲ್ಯಮಾಪನ ಮಾತ್ರ. ಅಂತಿಮ ಅನುಮೋದನೆಯು ಅಧಿಕೃತ ದಾಖಲೆ ಪರಿಶೀಲನೆ ಮತ್ತು ಸರ್ಕಾರಿ ಪೋರ್ಟಲ್ ದೃಢೀಕರಣಕ್ಕೆ ಒಳಪಟ್ಟಿರುತ್ತದೆ.",
    "ml": "ഇത് പ്രാഥമിക യോഗ്യതാ വിലയിരുത്തൽ മാത്രമാണ്. അന്തിമ അംഗീകാരം ഔദ്യോഗിക രേഖാ പരിശോധനയ്ക്കും സർക്കാർ പോർട്ടൽ സ്ഥിരീകരണത്തിനും വിധേയമാണ്.",
    "pa": "ਇਹ ਸਿਰਫ਼ ਮੁਢਲੀ ਯੋਗਤਾ ਜਾਂਚ ਹੈ। ਅੰਤਿਮ ਮਨਜ਼ੂਰੀ ਸਰਕਾਰੀ ਦਸਤਾਵੇਜ਼ਾਂ ਦੀ ਪੜਤਾਲ ਅਤੇ ਅਧਿਕਾਰਤ ਪੋਰਟਲ ਦੀ ਪੁਸ਼ਟੀ 'ਤੇ ਨਿਰਭਰ ਕਰਦੀ ਹੈ।",
    "or": "ଏହା କେବଳ ପ୍ରାଥମିକ ଯୋଗ୍ୟତା ମୂଲ୍ୟାଙ୍କନ। ଚୂଡ଼ାନ୍ତ ଅନୁମୋଦନ ସରକାରୀ ଦସ୍ତାବିଜ ଯାଞ୍ଚ ଏବଂ ପୋର୍ଟାଲ ନିଶ୍ଚିତକରଣ ଉପରେ ନିର୍ଭର କରେ।",
    "as": "এইটো কেৱল প্ৰাথমিক যোগ্যতা মূল্যায়ন। চূড়ান্ত অনুমোদন চৰকাৰী নথি পৰীক্ষা আৰু অফিচিয়েল প'ৰ্টেল নিশ্চিতকৰণৰ অধীন।",
    "ur": "یہ صرف ابتدائی اہلیت کا جائزہ ہے۔ حتمی منظوری سرکاری دستاویزات کی تصدیق اور آفیشل پورٹل کی توثیق سے مشروط ہے۔",
}

NATIVE_CHAT_PREAMBLES: Dict[str, str] = {
    "en": "Verified scheme information and deterministic eligibility results:",
    "hi": "सत्यापित योजना डेटा और पात्रता नियम इंजन के आधार पर जानकारी:",
    "bn": "যাচাইকৃত সরকারি প্রকল্প তথ্য ও যোগ্যতা ইঞ্জিনের ফলাফল:",
    "te": "ధృవీకరించబడిన ప్రభుత్వ పథకాల సమాచారం మరియు అర్హత ఫలితాలు:",
    "mr": "सत्यापित सरकारी योजना माहिती आणि पात्रता नियम इंजिनचे निकाल:",
    "ta": "சரிபார்க்கப்பட்ட அரசு திட்டத் தகவல்கள் மற்றும் தகுதி முடிவுகள்:",
    "gu": "ચકાસાયેલ સરકારી યોજના માહિતી અને પાત્રતા નિયમ એન્જિન પરિણામો:",
    "kn": "ಪರಿಶೀಲಿಸಿದ ಸರ್ಕಾರಿ ಯೋಜನೆ ಮಾಹಿತಿ ಮತ್ತು ಅರ್ಹತಾ ನಿಯಮ ಫಲಿತಾಂಶಗಳು:",
    "ml": "പരിശോധിച്ച സർക്കാർ പദ്ധതി വിവരങ്ങളും യോഗ്യതാ ഫലങ്ങളും:",
    "pa": "ਤਸਦੀਕਸ਼ੁਦਾ ਸਰਕਾਰੀ ਸਕੀਮ ਜਾਣਕਾਰੀ ਅਤੇ ਯੋਗਤਾ ਨਿਯਮ ਇੰਜਣ ਦੇ ਨਤੀਜੇ:",
    "or": "ଯାଞ୍ଚ କରାଯାଇଥିବା ସରକାରୀ ଯୋଜନା ତଥ୍ୟ ଏବଂ ଯୋଗ୍ୟତା ଫଳାଫଳ:",
    "as": "সত্যাপিত চৰকাৰী আঁচনিৰ তথ্য আৰু যোগ্যতা ইঞ্জিনৰ ফলাফল:",
    "ur": "تصدیق شدہ سرکاری اسکیم کی معلومات اور اہلیت کے نتائج:",
}

NATIVE_STATUS_LABELS: Dict[str, Dict[str, str]] = {
    "en": {"ELIGIBLE": "Eligible", "POTENTIALLY_ELIGIBLE": "Potentially Eligible", "NEEDS_VERIFICATION": "Needs Official Verification", "NOT_ELIGIBLE": "Not Eligible"},
    "hi": {"ELIGIBLE": "पात्र", "POTENTIALLY_ELIGIBLE": "संभावित पात्र", "NEEDS_VERIFICATION": "सत्यापन आवश्यक", "NOT_ELIGIBLE": "पात्र नहीं"},
    "bn": {"ELIGIBLE": "যোগ্য", "POTENTIALLY_ELIGIBLE": "সম্ভাব্য যোগ্য", "NEEDS_VERIFICATION": "যাচাই প্রয়োজন", "NOT_ELIGIBLE": "যোগ্য নন"},
    "te": {"ELIGIBLE": "అర్హులు", "POTENTIALLY_ELIGIBLE": "సందేహాస్పద అర్హత", "NEEDS_VERIFICATION": "ధృవీకరణ అవసరం", "NOT_ELIGIBLE": "అర్హులు కారు"},
    "mr": {"ELIGIBLE": "पात्र", "POTENTIALLY_ELIGIBLE": "संभाव्य पात्र", "NEEDS_VERIFICATION": "पडताळणी आवश्यक", "NOT_ELIGIBLE": "पात्र नाही"},
    "ta": {"ELIGIBLE": "தகுதியானவர்", "POTENTIALLY_ELIGIBLE": "சாத்தியமான தகுதி", "NEEDS_VERIFICATION": "சரிபார்ப்பு தேவை", "NOT_ELIGIBLE": "தகுதியில்லை"},
    "gu": {"ELIGIBLE": "પાત્ર", "POTENTIALLY_ELIGIBLE": "સંભવિત પાત્ર", "NEEDS_VERIFICATION": "ચકાસણી જરૂરી", "NOT_ELIGIBLE": "પાત્ર નથી"},
    "kn": {"ELIGIBLE": "ಅರ್ಹರು", "POTENTIALLY_ELIGIBLE": "ಸಂಭವನೀಯ ಅರ್ಹತೆ", "NEEDS_VERIFICATION": "ಪರಿಶೀಲನೆ ಅಗತ್ಯ", "NOT_ELIGIBLE": "ಅರ್ಹರಲ್ಲ"},
    "ml": {"ELIGIBLE": "യോഗ്യൻ", "POTENTIALLY_ELIGIBLE": "സാധ്യതയുള്ള യോഗ്യത", "NEEDS_VERIFICATION": "പരിശോധന ആവശ്യമാണ്", "NOT_ELIGIBLE": "യോഗ്യമല്ല"},
    "pa": {"ELIGIBLE": "ਯੋਗ", "POTENTIALLY_ELIGIBLE": "ਸੰਭਾਵਿਤ ਯੋਗ", "NEEDS_VERIFICATION": "ਤਸਦੀਕ ਲੋੜੀਂਦੀ", "NOT_ELIGIBLE": "ਯੋਗ ਨਹੀਂ"},
    "or": {"ELIGIBLE": "ଯୋଗ୍ୟ", "POTENTIALLY_ELIGIBLE": "ସମ୍ଭାବ୍ୟ ଯୋଗ୍ୟ", "NEEDS_VERIFICATION": "ଯାଞ୍ଚ ଆବଶ୍ୟକ", "NOT_ELIGIBLE": "ଯୋଗ୍ୟ ନୁହଁନ୍ତି"},
    "as": {"ELIGIBLE": "যোগ্য", "POTENTIALLY_ELIGIBLE": "সম্ভাব্য যোগ্য", "NEEDS_VERIFICATION": "সত্যাপন আৱশ্যক", "NOT_ELIGIBLE": "যোগ্য নহয়"},
    "ur": {"ELIGIBLE": "اہل", "POTENTIALLY_ELIGIBLE": "ممکنہ اہل", "NEEDS_VERIFICATION": "تصدیق درکار", "NOT_ELIGIBLE": "نااہل"},
}


class TranslatedSchemePayload(BaseModel):
    name: str
    short_description: str
    description: str
    benefits: str
    eligibility_summary: str


def normalize_lang(lang: Optional[str]) -> str:
    code = (lang or "en").strip().lower()
    return code if code in SUPPORTED_LANGUAGES else "en"


def get_disclaimer(lang: str) -> str:
    return NATIVE_DISCLAIMERS.get(normalize_lang(lang), NATIVE_DISCLAIMERS["en"])


def get_chat_preamble(lang: str) -> str:
    return NATIVE_CHAT_PREAMBLES.get(normalize_lang(lang), NATIVE_CHAT_PREAMBLES["en"])


def get_status_label(lang: str, status: str) -> str:
    mapping = NATIVE_STATUS_LABELS.get(normalize_lang(lang), NATIVE_STATUS_LABELS["en"])
    return mapping.get(status, status)


class TranslationService:
    """Translates and caches scheme fields in SQLite/PostgreSQL across 11 Indian languages."""

    def __init__(self):
        self.settings = get_settings()

    def _translate_scheme_with_gemini(self, scheme: Scheme, lang: str) -> Optional[TranslatedSchemePayload]:
        if not self.settings.gemini_configured:
            return None
        lang_name = SUPPORTED_LANGUAGES[lang]["name"]
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            llm = ChatGoogleGenerativeAI(
                model=self.settings.GEMINI_MODEL,
                google_api_key=self.settings.normalized_gemini_key,
                temperature=0.1,
            ).with_structured_output(TranslatedSchemePayload)
            prompt = (
                f"Translate the following Indian Government Scheme details accurately into {lang_name} ({lang}). "
                f"Preserve all numbers, currency amounts (₹), and official terms accurately.\n\n"
                f"name: {scheme.name}\n"
                f"short_description: {scheme.short_description}\n"
                f"description: {scheme.description}\n"
                f"benefits: {scheme.benefits}\n"
                f"eligibility_summary: {scheme.eligibility_summary}"
            )
            return llm.invoke(prompt)
        except Exception as exc:
            logger.warning("Gemini translation failed for %s -> %s: %s", scheme.id, lang, exc)
            return None

    def translate_text(self, text: str, lang: str) -> str:
        """Translate free-form explanation text into target language via Gemini if configured."""
        code = normalize_lang(lang)
        if code == "en" or not text or not self.settings.gemini_configured:
            return text
        lang_name = SUPPORTED_LANGUAGES[code]["name"]
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            llm = ChatGoogleGenerativeAI(
                model=self.settings.GEMINI_MODEL,
                google_api_key=self.settings.normalized_gemini_key,
                temperature=0.1,
            )
            resp = llm.invoke(
                f"Translate this Indian government scheme eligibility text cleanly into {lang_name} ({code}) "
                f"without changing any numbers, status, or URLs:\n\n{text}"
            )
            from app.services.gemini_service import GeminiService

            content = GeminiService._extract_text_content(resp.content)
            return content or text
        except Exception as exc:
            logger.warning("Gemini text translation failed (%s): %s", code, exc)
            return text

    def get_localized_scheme(
        self,
        db: Session,
        scheme: Scheme,
        lang: Optional[str],
    ) -> Dict[str, str]:
        """Return localized fields for a scheme, caching translations in `scheme_translations`."""
        code = normalize_lang(lang)
        if code == "en":
            return {
                "name": scheme.name,
                "short_description": scheme.short_description,
                "description": scheme.description,
                "benefits": scheme.benefits,
                "eligibility_summary": scheme.eligibility_summary,
            }
        if code == "hi":
            return {
                "name": scheme.name_hi,
                "short_description": scheme.short_description_hi,
                "description": scheme.description_hi,
                "benefits": scheme.benefits_hi,
                "eligibility_summary": scheme.eligibility_summary_hi,
            }

        cached = (
            db.query(SchemeTranslation)
            .filter(
                SchemeTranslation.scheme_id == scheme.id,
                SchemeTranslation.language_code == code,
            )
            .first()
        )
        if cached:
            return {
                "name": cached.name,
                "short_description": cached.short_description,
                "description": cached.description,
                "benefits": cached.benefits,
                "eligibility_summary": cached.eligibility_summary,
            }

        translated = self._translate_scheme_with_gemini(scheme, code)
        if translated:
            record = SchemeTranslation(
                scheme_id=scheme.id,
                language_code=code,
                name=translated.name,
                short_description=translated.short_description,
                description=translated.description,
                benefits=translated.benefits,
                eligibility_summary=translated.eligibility_summary,
            )
            db.add(record)
            db.commit()
            return translated.model_dump()

        # When Gemini key is absent, cache clean fallback fields tagged with native language header
        lang_native = SUPPORTED_LANGUAGES[code]["native"]
        fallback = {
            "name": f"{scheme.name}",
            "short_description": f"[{lang_native}] {scheme.short_description}",
            "description": f"[{lang_native}] {scheme.description}",
            "benefits": scheme.benefits,
            "eligibility_summary": scheme.eligibility_summary,
        }
        record = SchemeTranslation(
            scheme_id=scheme.id,
            language_code=code,
            **fallback,
        )
        db.add(record)
        db.commit()
        return fallback
