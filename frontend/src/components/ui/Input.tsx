import React from "react";
import { cn } from "@/utils/cn";

export const Input = React.forwardRef<
  HTMLInputElement,
  React.InputHTMLAttributes<HTMLInputElement>
>(({ className, ...props }, ref) => (
  <input
    ref={ref}
    className={cn(
      "flex h-10 w-full rounded-xl border border-[#E5DFD5] bg-white px-3.5 py-2 text-sm text-[#1E242B] placeholder:text-[#8A94A3] transition focus:outline-none focus:border-[#E86F1F] focus:ring-2 focus:ring-[#E86F1F]/20 disabled:cursor-not-allowed disabled:bg-[#F3EFEA]",
      className
    )}
    {...props}
  />
));
Input.displayName = "Input";

export const Select = React.forwardRef<
  HTMLSelectElement,
  React.SelectHTMLAttributes<HTMLSelectElement>
>(({ className, children, ...props }, ref) => (
  <select
    ref={ref}
    className={cn(
      "flex h-10 w-full rounded-xl border border-[#E5DFD5] bg-white px-3.5 py-2 text-sm text-[#1E242B] transition focus:outline-none focus:border-[#E86F1F] focus:ring-2 focus:ring-[#E86F1F]/20 disabled:cursor-not-allowed disabled:bg-[#F3EFEA]",
      className
    )}
    {...props}
  >
    {children}
  </select>
));
Select.displayName = "Select";
