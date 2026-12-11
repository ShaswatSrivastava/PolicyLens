import React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/utils/cn";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-full text-sm font-medium transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E86F1F]/40 disabled:pointer-events-none disabled:opacity-50",
  {
    variants: {
      variant: {
        primary:
          "bg-[#1E242B] text-white hover:bg-[#2E3640] shadow-sm active:scale-[0.99]",
        accent:
          "bg-[#E86F1F] text-white hover:bg-[#CF5B10] shadow-sm active:scale-[0.99]",
        emerald:
          "bg-[#138808] text-white hover:bg-[#0F5132] shadow-sm active:scale-[0.99]",
        secondary:
          "bg-white text-[#1E242B] border border-[#E5DFD5] hover:bg-[#F3EFEA] hover:border-[#D4CBBF] shadow-soft",
        ghost:
          "text-[#4A5568] hover:bg-[#F3EFEA] hover:text-[#1E242B]",
        danger: "bg-rose-600 text-white hover:bg-rose-700",
      },
      size: {
        sm: "h-9 px-4 text-xs",
        md: "h-10 px-5 text-sm",
        lg: "h-12 px-7 text-sm font-semibold",
      },
    },
    defaultVariants: {
      variant: "primary",
      size: "md",
    },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, ...props }, ref) => (
    <button
      ref={ref}
      className={cn(buttonVariants({ variant, size }), className)}
      {...props}
    />
  )
);
Button.displayName = "Button";
