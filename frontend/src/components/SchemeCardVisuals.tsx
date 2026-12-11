import {
  BadgeIndianRupee,
  CreditCard,
  FileText,
  GraduationCap,
  HeartPulse,
  Home,
  Landmark,
  MapPin,
  ShieldCheck,
  Sprout,
  Store,
  Users,
} from "lucide-react";
import type { RequiredDocument } from "@/types";
import { Badge } from "@/components/ui/Badge";

export function getCategoryVisual(category: string) {
  const lower = (category || "").toLowerCase();
  if (lower.includes("agri")) {
    return {
      image: "/images/categories/agriculture.jpg",
      Icon: Sprout,
      accentClass: "text-[#138808]",
    };
  }
  if (lower.includes("health")) {
    return {
      image: "/images/categories/healthcare.jpg",
      Icon: HeartPulse,
      accentClass: "text-[#E86F1F]",
    };
  }
  if (lower.includes("hous")) {
    return {
      image: "/images/categories/housing.jpg",
      Icon: Home,
      accentClass: "text-[#0F5132]",
    };
  }
  if (lower.includes("educ")) {
    return {
      image: "/images/categories/education.jpg",
      Icon: GraduationCap,
      accentClass: "text-[#E86F1F]",
    };
  }
  if (lower.includes("women") || lower.includes("child")) {
    return {
      image: "/images/categories/women_child.jpg",
      Icon: Users,
      accentClass: "text-[#CF5B10]",
    };
  }
  if (lower.includes("skill") || lower.includes("employ")) {
    return {
      image: "/images/categories/education.jpg",
      Icon: GraduationCap,
      accentClass: "text-[#0F5132]",
    };
  }
  if (lower.includes("urban") || lower.includes("livelihood") || lower.includes("msme") || lower.includes("startup")) {
    return {
      image: "/images/categories/social_security.jpg",
      Icon: Store,
      accentClass: "text-[#E86F1F]",
    };
  }
  return {
    image: "/images/categories/social_security.jpg",
    Icon: ShieldCheck,
    accentClass: "text-[#138808]",
  };
}

function getDocumentBadgeInfo(docName: string) {
  const lower = docName.toLowerCase();
  if (lower.includes("aadhaar")) {
    return { label: "Aadhaar", Icon: CreditCard };
  }
  if (lower.includes("bank") || lower.includes("passbook")) {
    return { label: "Bank Passbook", Icon: Landmark };
  }
  if (lower.includes("land") || lower.includes("khatauni") || lower.includes("patta")) {
    return { label: "Land Record", Icon: MapPin };
  }
  if (lower.includes("income") || lower.includes("itr") || lower.includes("salary")) {
    return { label: "Income Certificate", Icon: BadgeIndianRupee };
  }
  if (lower.includes("marksheet") || lower.includes("college") || lower.includes("bonafide")) {
    return { label: "Academic Proof", Icon: GraduationCap };
  }
  return { label: docName.split("(")[0].trim().slice(0, 18), Icon: FileText };
}

export function DocumentBadges({ documents }: { documents?: RequiredDocument[] }) {
  if (!documents || documents.length === 0) return null;

  const seen = new Set<string>();
  const uniqueBadges = [];
  for (const doc of documents) {
    const info = getDocumentBadgeInfo(doc.document_name);
    if (!seen.has(info.label)) {
      seen.add(info.label);
      uniqueBadges.push(info);
    }
    if (uniqueBadges.length >= 4) break;
  }

  return (
    <div className="flex flex-wrap gap-1.5">
      {uniqueBadges.map(({ label, Icon }) => (
        <Badge key={label} variant="neutral" className="py-0.5 px-2.5 text-[11px]">
          <Icon className="h-3 w-3 text-[#4A5568]" />
          <span>{label}</span>
        </Badge>
      ))}
    </div>
  );
}
