import { Link } from "react-router-dom";
import { ShieldCheck } from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";

export function Footer() {
  const { t } = useLanguage();

  return (
    <footer className="border-t border-[#E5DFD5] bg-[#F3EFEA] mt-16">
      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 gap-8 md:grid-cols-4">
          <div className="md:col-span-2 space-y-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-7 w-7 items-center justify-center rounded-full bg-[#1E242B] text-white">
                <ShieldCheck className="h-4 w-4 text-[#E86F1F]" />
              </div>
              <span className="text-base font-bold text-[#1E242B]">PolicyLens</span>
            </div>
            <p className="max-w-md text-sm leading-relaxed text-[#4A5568]">
              {t(
                "Explainable AI and deterministic rule-based eligibility assistance for Indian citizens across Central and State welfare schemes.",
                "केंद्रीय और राज्य सरकारी कल्याणकारी योजनाओं के लिए भारतीय नागरिकों हेतु पारदर्शी पात्रता और AI सहायता मंच।"
              )}
            </p>
          </div>

          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-[#1E242B] mb-3">
              {t("Platform", "प्लेटफ़ॉर्म")}
            </h4>
            <ul className="space-y-2 text-sm text-[#4A5568]">
              <li>
                <Link to="/schemes" className="hover:text-[#E86F1F]">
                  {t("Explore Schemes", "योजनाएं खोजें")}
                </Link>
              </li>
              <li>
                <Link to="/eligibility" className="hover:text-[#E86F1F]">
                  {t("Eligibility Checker", "पात्रता जांच")}
                </Link>
              </li>
              <li>
                <Link to="/assistant" className="hover:text-[#E86F1F]">
                  {t("AI Assistant", "AI सहायक")}
                </Link>
              </li>
              <li>
                <Link to="/sync-scheme" className="hover:text-[#E86F1F]">
                  {t("Add / Sync Scheme", "नई योजना जोड़ें")}
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-[#1E242B] mb-3">
              {t("Official Portals", "आधिकारिक पोर्टल")}
            </h4>
            <ul className="space-y-2 text-sm text-[#4A5568]">
              <li>
                <a href="https://www.myscheme.gov.in" target="_blank" rel="noreferrer" className="hover:text-[#E86F1F]">
                  myScheme.gov.in
                </a>
              </li>
              <li>
                <a href="https://pmkisan.gov.in" target="_blank" rel="noreferrer" className="hover:text-[#E86F1F]">
                  pmkisan.gov.in
                </a>
              </li>
              <li>
                <a href="https://pmjay.gov.in" target="_blank" rel="noreferrer" className="hover:text-[#E86F1F]">
                  pmjay.gov.in
                </a>
              </li>
              <li>
                <a href="https://scholarships.gov.in" target="_blank" rel="noreferrer" className="hover:text-[#E86F1F]">
                  scholarships.gov.in
                </a>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-8 border-t border-[#E5DFD5] pt-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between text-xs text-[#4A5568]">
          <p>
            {t(
              "Disclaimer: PolicyLens is an independent informational portal, not an official government website. Final eligibility and approvals are determined solely by the respective government authorities.",
              "अस्वीकरण: PolicyLens एक स्वतंत्र सूचनात्मक पोर्टल है, आधिकारिक सरकारी वेबसाइट नहीं। अंतिम पात्रता और स्वीकृति संबंधित सरकारी विभागों द्वारा ही निर्धारित होती है।"
            )}
          </p>
          <p className="shrink-0">© {new Date().getFullYear()} PolicyLens</p>
        </div>
      </div>
    </footer>
  );
}
