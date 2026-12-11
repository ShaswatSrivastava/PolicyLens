import React, { useState } from "react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";

export function MainLayout({ children }: { children: React.ReactNode }) {
  const [fontScale, setFontScale] = useState(100);

  const handleFontScale = (action: "dec" | "reset" | "inc") => {
    setFontScale((prev) => {
      const next =
        action === "reset"
          ? 100
          : action === "inc"
          ? Math.min(115, prev + 5)
          : Math.max(90, prev - 5);
      document.documentElement.style.fontSize = `${next}%`;
      return next;
    });
  };

  return (
    <div className="flex min-h-screen flex-col bg-[#FAF8F5] text-[#1E242B]">
      <Navbar onFontScale={handleFontScale} />
      <div className="flex flex-1 flex-col lg:pl-60">
        <main className="flex-1">{children}</main>
        <Footer />
      </div>
    </div>
  );
}
