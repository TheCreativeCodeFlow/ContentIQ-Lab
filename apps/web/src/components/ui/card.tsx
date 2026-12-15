import * as React from "react";
import { cn } from "@/lib/utils";

export function Card({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "rounded-xl border border-slate-800 bg-slate-900/90 p-5 shadow-sm",
        className,
      )}
      {...props}
    />
  );
}

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  tone?: "neutral" | "accent" | "success" | "warn" | "danger";
}

export function Badge({
  children,
  tone = "neutral",
  className,
  ...props
}: BadgeProps) {
  const tones = {
    neutral: "border-slate-700 bg-slate-800/90 text-slate-200",
    accent: "border-sky-500/40 bg-sky-500/15 text-sky-200",
    success: "border-emerald-500/40 bg-emerald-500/15 text-emerald-200",
    warn: "border-amber-500/40 bg-amber-500/15 text-amber-200",
    danger: "border-rose-500/40 bg-rose-500/15 text-rose-200",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium",
        tones[tone],
        className,
      )}
      {...props}
    >
      {children}
    </span>
  );
}
