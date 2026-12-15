import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex min-h-[40px] items-center justify-center gap-2 rounded-lg text-sm font-medium transition-colors disabled:pointer-events-none disabled:opacity-50 cursor-pointer",
  {
    variants: {
      variant: {
        primary: "bg-sky-400 text-slate-950 hover:bg-sky-300 font-semibold px-4 py-2",
        secondary:
          "bg-slate-800 text-slate-100 border border-slate-700 hover:bg-slate-700 px-4 py-2",
        ghost: "text-slate-300 hover:bg-slate-800/80 hover:text-slate-50 px-3 py-2",
        danger: "bg-rose-600 text-white hover:bg-rose-500 font-semibold px-4 py-2",
      },
      size: {
        default: "min-h-[40px]",
        sm: "min-h-[34px] px-3 text-xs",
      },
    },
    defaultVariants: {
      variant: "primary",
      size: "default",
    },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

export function Button({ className, variant, size, type = "button", ...props }: ButtonProps) {
  return (
    <button type={type} className={cn(buttonVariants({ variant, size }), className)} {...props} />
  );
}
