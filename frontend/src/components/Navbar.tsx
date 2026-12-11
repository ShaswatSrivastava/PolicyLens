import { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import {
  FileText,
  Home,
  LayoutDashboard,
  LogIn,
  LogOut,
  Menu,
  MessageSquareText,
  Mic,
  PlusCircle,
  Search,
  ShieldCheck,
  UserPlus,
  X,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { LanguageSelector } from "@/components/LanguageSelector";

function AshokaChakraMark({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      className={className}
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="9" />
      <circle cx="12" cy="12" r="2" />
      <path d="M12 3v7M12 14v7M3 12h7M14 12h7M5.6 5.6l5 5M13.4 13.4l5 5M18.4 5.6l-5 5M10.6 13.4l-5 5" />
    </svg>
  );
}

export function Navbar({
  onFontScale,
}: {
  onFontScale?: (delta: "dec" | "reset" | "inc") => void;
}) {
  const { user, logout } = useAuth();
  const { t } = useLanguage();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-all ${
      isActive
        ? "bg-[#E86F1F] text-white shadow-sm"
        : "text-[#4A5568] hover:bg-[#FAF8F5] hover:text-[#1E242B]"
    }`;

  const sidebarContent = (onClose?: () => void) => (
    <div className="flex h-full flex-col justify-between bg-white px-3.5 py-5">
      <div className="space-y-6">
        <Link
          to="/"
          onClick={onClose}
          className="flex items-center gap-2.5 px-2"
        >
          <div className="flex h-9 w-9 items-center justify-center rounded-full border border-[#E5DFD5] bg-[#FAF8F5] shadow-sm">
            <AshokaChakraMark className="h-5 w-5 text-[#000080]" />
          </div>
          <div>
            <span className="block text-base font-bold tracking-tight text-[#1E242B]">
              PolicyLens
            </span>
            <span className="block text-[11px] font-semibold text-[#138808]">
              Digital India Assist
            </span>
          </div>
        </Link>

        <div>
          <div className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-wider text-[#8A94A3]">
            {t("MAIN", "मुख्य")}
          </div>
          <nav className="space-y-1">
            <NavLink to="/" end className={linkClass} onClick={onClose}>
              <Home className="h-4 w-4 shrink-0" />
              <span>{t("Home", "होम")}</span>
            </NavLink>
            <NavLink to="/dashboard" className={linkClass} onClick={onClose}>
              <LayoutDashboard className="h-4 w-4 shrink-0" />
              <span>{t("Dashboard", "डैशबोर्ड")}</span>
            </NavLink>
            <NavLink to="/eligibility" className={linkClass} onClick={onClose}>
              <ShieldCheck className="h-4 w-4 shrink-0" />
              <span>{t("Eligibility", "पात्रता जांच")}</span>
            </NavLink>
            <NavLink to="/assistant" className={linkClass} onClick={onClose}>
              <MessageSquareText className="h-4 w-4 shrink-0" />
              <span>{t("AI Assistant", "AI सहायक")}</span>
            </NavLink>
          </nav>
        </div>

        <div>
          <div className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-wider text-[#8A94A3]">
            {t("RESOURCES", "संसाधन")}
          </div>
          <nav className="space-y-1">
            <NavLink to="/schemes" className={linkClass} onClick={onClose}>
              <Search className="h-4 w-4 shrink-0" />
              <span>{t("Explore Schemes", "योजनाएं खोजें")}</span>
            </NavLink>
            <NavLink to="/checklists" className={linkClass} onClick={onClose}>
              <FileText className="h-4 w-4 shrink-0" />
              <span>{t("Documents", "दस्तावेज़")}</span>
            </NavLink>
            <NavLink to="/sync-scheme" className={linkClass} onClick={onClose}>
              <PlusCircle className="h-4 w-4 shrink-0" />
              <span>{t("Add / Sync Scheme", "नई योजना जोड़ें")}</span>
            </NavLink>
          </nav>
        </div>
      </div>

      {/* Bottom Auth Section */}
      <div className="border-t border-[#E5DFD5] pt-4 space-y-2">
        {user ? (
          <div className="rounded-xl bg-[#FAF8F5] border border-[#E5DFD5] p-3">
            <div className="text-xs font-semibold text-[#1E242B] truncate">
              {user.name}
            </div>
            <div className="text-[11px] text-[#4A5568] truncate">{user.email}</div>
            <button
              type="button"
              onClick={() => {
                logout();
                onClose?.();
                navigate("/");
              }}
              className="mt-2.5 inline-flex items-center gap-1.5 text-xs font-medium text-rose-700 hover:underline"
            >
              <LogOut className="h-3.5 w-3.5" />
              {t("Sign Out", "लॉग आउट")}
            </button>
          </div>
        ) : (
          <div className="space-y-1.5">
            <Link
              to="/login"
              onClick={onClose}
              className="flex items-center gap-2 rounded-xl border border-[#E5DFD5] bg-[#FAF8F5] px-3 py-2 text-xs font-semibold text-[#1E242B] hover:bg-[#F3EFEA]"
            >
              <LogIn className="h-3.5 w-3.5 text-[#E86F1F]" />
              {t("Citizen Login", "लॉगिन")}
            </Link>
            <Link
              to="/register"
              onClick={onClose}
              className="flex items-center gap-2 rounded-xl bg-[#E86F1F] px-3 py-2 text-xs font-semibold text-white hover:bg-[#CF5B10]"
            >
              <UserPlus className="h-3.5 w-3.5" />
              {t("Create Account", "नया खाता बनाएं")}
            </Link>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Fixed Left Sidebar */}
      <aside className="hidden lg:fixed lg:inset-y-0 lg:left-0 lg:z-40 lg:flex lg:w-60 lg:flex-col lg:border-r lg:border-[#E5DFD5] lg:bg-white">
        {sidebarContent()}
      </aside>

      {/* Top Official Utility Strip */}
      <header className="sticky top-0 z-30 border-b border-[#E5DFD5] bg-white/95 backdrop-blur-md lg:pl-60">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-2.5 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden rounded-lg p-1.5 text-[#1E242B] hover:bg-[#F3EFEA]"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <AshokaChakraMark className="hidden sm:block h-4 w-4 text-[#000080] shrink-0" />
            <span className="truncate text-xs font-medium text-[#4A5568]">
              {t(
                "National & State Welfare Discovery Portal",
                "राष्ट्रीय एवं राज्य जनकल्याण योजना पोर्टल"
              )}
            </span>
            <span className="hidden md:inline-flex items-center rounded-full bg-[#EAF7EE] border border-[#BCE3C8] px-2.5 py-0.5 text-[11px] font-semibold text-[#138808]">
              {t("Verified Catalog", "सत्यापित सूची")}
            </span>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {onFontScale && (
              <div
                className="hidden sm:inline-flex items-center rounded-full border border-[#E5DFD5] bg-[#FAF8F5] px-1.5 py-0.5 text-[11px] font-semibold text-[#4A5568]"
                aria-label="Accessibility font size controls"
              >
                <button
                  type="button"
                  onClick={() => onFontScale("dec")}
                  className="px-1.5 py-0.5 hover:text-[#1E242B]"
                  title="Decrease text size"
                >
                  A-
                </button>
                <button
                  type="button"
                  onClick={() => onFontScale("reset")}
                  className="px-1.5 py-0.5 hover:text-[#1E242B]"
                  title="Reset text size"
                >
                  A
                </button>
                <button
                  type="button"
                  onClick={() => onFontScale("inc")}
                  className="px-1.5 py-0.5 hover:text-[#1E242B]"
                  title="Increase text size"
                >
                  A+
                </button>
              </div>
            )}

            <button
              type="button"
              onClick={() => navigate("/assistant")}
              className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-[#E5DFD5] bg-white text-[#4A5568] hover:border-[#E86F1F] hover:text-[#E86F1F] transition-colors"
              title={t("Voice & AI Welfare Assistant", "AI कल्याण सहायक")}
              aria-label="Open AI Assistant"
            >
              <Mic className="h-3.5 w-3.5" />
            </button>

            <LanguageSelector />
          </div>
        </div>
      </header>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-[#1E242B]/25"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative z-10 w-64 max-w-[80vw] h-full border-r border-[#E5DFD5] bg-white shadow-xl">
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              className="absolute right-3 top-4 rounded-lg p-1.5 text-[#4A5568] hover:bg-[#F3EFEA]"
              aria-label="Close navigation menu"
            >
              <X className="h-4 w-4" />
            </button>
            {sidebarContent(() => setMobileOpen(false))}
          </div>
        </div>
      )}
    </>
  );
}
