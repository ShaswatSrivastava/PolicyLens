import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, Languages, Search } from "lucide-react";
import { SUPPORTED_LANGUAGES, useLanguage } from "@/context/LanguageContext";
import type { Language } from "@/types";

export function LanguageSelector({ compact = false }: { compact?: boolean }) {
  const { language, setLanguage, currentLanguageMeta } = useLanguage();
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  const filtered = SUPPORTED_LANGUAGES.filter((lang) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      lang.name.toLowerCase().includes(q) ||
      lang.native.toLowerCase().includes(q) ||
      lang.code.toLowerCase().includes(q)
    );
  });

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-label="Select Indian language"
        aria-expanded={open}
        className="inline-flex items-center gap-1.5 rounded-full border border-[#E5DFD5] bg-white px-3 py-1.5 text-xs font-medium text-[#1E242B] hover:border-[#D4CBBF] hover:bg-[#FAF8F5] transition-colors"
      >
        <Languages className="h-3.5 w-3.5 text-[#E86F1F]" />
        <span>{compact ? currentLanguageMeta.code.toUpperCase() : currentLanguageMeta.native}</span>
        <ChevronDown className="h-3 w-3 text-[#4A5568]" />
      </button>

      {open && (
        <div className="absolute right-0 z-50 mt-2 w-64 rounded-2xl border border-[#E5DFD5] bg-white p-2 shadow-card">
          <div className="relative mb-2">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[#8A94A3]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search language..."
              className="w-full rounded-xl border border-[#E5DFD5] bg-[#FAF8F5] py-1.5 pl-8 pr-3 text-xs text-[#1E242B] placeholder:text-[#8A94A3] focus:border-[#E86F1F] focus:outline-none"
              autoFocus
            />
          </div>

          <div className="max-h-64 overflow-y-auto space-y-0.5">
            {filtered.length === 0 ? (
              <div className="px-3 py-2 text-xs text-[#4A5568]">No matching language</div>
            ) : (
              filtered.map((lang) => {
                const active = lang.code === language;
                return (
                  <button
                    key={lang.code}
                    type="button"
                    onClick={() => {
                      setLanguage(lang.code as Language);
                      setOpen(false);
                      setSearch("");
                    }}
                    className={`flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs transition-colors ${
                      active
                        ? "bg-[#FFF3EA] font-semibold text-[#CF5B10]"
                        : "text-[#1E242B] hover:bg-[#FAF8F5]"
                    }`}
                  >
                    <div>
                      <span>{lang.native}</span>
                      <span className="ml-1.5 text-[#4A5568]">({lang.name})</span>
                    </div>
                    {active && <Check className="h-3.5 w-3.5 text-[#E86F1F]" />}
                  </button>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
}
