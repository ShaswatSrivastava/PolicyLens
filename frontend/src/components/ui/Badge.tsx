import React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/utils/cn";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium border",
  {
    variants: {
      variant: {
        neutral: "bg-[#F3EFEA] text-[#4A5568] border-[#E5DFD5]",
        blue: "bg-[#FFF3EA] text-[#CF5B10] border-[#F6D5BE]",
        violet: "bg-[#F3EFEA] text-[#1E242B] border-[#DFD6C7]",
        emerald: "bg-[#EAF7EE] text-[#0F5132] border-[#BCE3C8]",
        amber: "bg-[#FFF8E6] text-[#9A5B00] border-[#F3DFA8]",
        rose: "bg-rose-50 text-rose-700 border-rose-200/80",
      },
    },
    defaultVariants: {
      variant: "neutral",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
