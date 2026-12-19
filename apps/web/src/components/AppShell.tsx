"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  CalendarClock,
  Clock,
  FileText,
  Film,
  FlaskConical,
  FolderKanban,
  GitCompareArrows,
  LayoutDashboard,
  Lock,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  ShieldCheck,
  UserCircle2,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/card";

const ACTIVE_NAV = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/library", label: "Content Library", icon: FolderKanban },
  { href: "/media", label: "Video Import & Preview", icon: Film },
  { href: "/analytics", label: "Performance & Imports", icon: BarChart3 },
  { href: "/compare", label: "Cohort Comparator", icon: GitCompareArrows },
  { href: "/experiments", label: "Experiments & Recs", icon: FlaskConical },
  { href: "/planner", label: "Weekly Planner", icon: CalendarClock },
  { href: "/reports", label: "Portable Reports", icon: FileText },
  { href: "/time-tracker", label: "Production Time Tracker", icon: Clock },
  { href: "/profile", label: "Creator Profile", icon: UserCircle2 },
  { href: "/settings", label: "Settings", icon: Settings },
];

const FUTURE_NAV = [
  { label: "Grounded Assistant", release: "M3" },
  { label: "Forecasting (Gated)", release: "M4" },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const isActive = (href: string) =>
    href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);

  const navContent = (
    <div className="flex h-full flex-col justify-between gap-6 p-3">
      <div className="space-y-6">
        <div className="flex items-center justify-between gap-2 px-2 pt-1">
          {!collapsed && (
            <div className="min-w-0">
              <p className="truncate text-sm font-bold tracking-tight text-slate-50">
                ContentIQ Lab
              </p>
              <p className="text-[11px] text-slate-400">Sprint 5 • M2 Decision Loop</p>
            </div>
          )}
          <button
            type="button"
            onClick={() => setCollapsed((v) => !v)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="hidden min-h-[36px] min-w-[36px] items-center justify-center rounded-lg border border-slate-800 bg-slate-900 text-slate-300 hover:bg-slate-800 hover:text-white lg:inline-flex"
          >
            {collapsed ? <PanelLeftOpen className="h-4 w-4" /> : <PanelLeftClose className="h-4 w-4" />}
          </button>
        </div>

        <nav aria-label="Primary" className="space-y-1">
          {ACTIVE_NAV.map((item) => {
            const Icon = item.icon;
            const active = isActive(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                aria-current={active ? "page" : undefined}
                title={collapsed ? item.label : undefined}
                className={cn(
                  "flex min-h-[42px] items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  active
                    ? "bg-sky-400/15 text-sky-200 border border-sky-400/30"
                    : "text-slate-300 hover:bg-slate-800/70 hover:text-white border border-transparent",
                )}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </Link>
            );
          })}
        </nav>

        {!collapsed && (
          <div className="space-y-2 border-t border-slate-800/90 pt-4">
            <p className="px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Upcoming Milestones
            </p>
            <ul className="space-y-1">
              {FUTURE_NAV.map((item) => (
                <li key={item.label}>
                  <button
                    type="button"
                    aria-disabled="true"
                    title={`${item.label} is scheduled for ${item.release} (gated after M2)`}
                    onClick={() => {}}
                    className="flex min-h-[36px] w-full cursor-not-allowed items-center justify-between gap-2 rounded-lg px-3 py-1.5 text-left text-xs text-slate-500"
                  >
                    <span className="flex items-center gap-2 truncate">
                      <Lock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                      <span className="truncate">{item.label}</span>
                    </span>
                    <span className="rounded bg-slate-900 px-1.5 py-0.5 text-[10px] text-slate-400">
                      {item.release}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {!collapsed && (
        <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs text-slate-300">
          <div className="flex items-center gap-2 font-medium text-emerald-300">
            <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>127.0.0.1 Local-Only</span>
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-slate-400">
            Media remains on disk. Zero cloud uploads or external telemetry.
          </p>
        </div>
      )}
    </div>
  );

  return (
    <div className="min-h-screen bg-[#070b14] text-slate-100 lg:flex">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      {/* Mobile Top Bar */}
      <header className="flex items-center justify-between border-b border-slate-800 bg-slate-950/90 px-4 py-3 lg:hidden">
        <span className="text-sm font-bold text-slate-50">ContentIQ Lab</span>
        <button
          type="button"
          onClick={() => setMobileOpen((v) => !v)}
          aria-expanded={mobileOpen}
          aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
          className="inline-flex min-h-[40px] min-w-[40px] items-center justify-center rounded-lg border border-slate-800 bg-slate-900 text-slate-200"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </header>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <aside className="border-b border-slate-800 bg-slate-950 lg:hidden">
          {navContent}
        </aside>
      )}

      {/* Desktop Sidebar */}
      <aside
        className={cn(
          "hidden shrink-0 border-r border-slate-800 bg-slate-950/80 transition-all duration-200 lg:block",
          collapsed ? "w-[68px]" : "w-[260px]",
        )}
      >
        {navContent}
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="hidden items-center justify-between border-b border-slate-800/80 bg-slate-950/40 px-6 py-3 lg:flex">
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <Badge tone="accent">M2 MVP Complete • Sprint 5</Badge>
            <span>Local PostgreSQL + Non-Destructive Media Inspection</span>
          </div>
          <Badge tone="success">Workspace: Personal</Badge>
        </header>

        <main id="main-content" tabIndex={-1} className="mx-auto w-full max-w-6xl flex-1 p-4 sm:p-6 lg:p-8">
          {children}
        </main>
      </div>
    </div>
  );
}
