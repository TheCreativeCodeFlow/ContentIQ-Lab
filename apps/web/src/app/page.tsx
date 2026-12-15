"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Clock, Film, FolderKanban, PlusCircle, Sparkles } from "lucide-react";
import { api, ApiError, type OverviewResponse } from "@/lib/api";
import { Badge, Card } from "@/components/ui/card";

export default function OverviewPage() {
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    api
      .getOverview("personal")
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err) => {
        if (active) setError(err instanceof ApiError ? err.message : "Could not reach local API.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-50">Overview</h1>
          <p className="mt-1 text-sm text-slate-400">
            Live local repository state for ContentIQ Lab. All counts originate from PostgreSQL.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            href="/library"
            className="inline-flex min-h-[40px] items-center gap-2 rounded-lg bg-sky-400 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-sky-300"
          >
            <PlusCircle className="h-4 w-4" aria-hidden="true" />
            New Content Project
          </Link>
          <Link
            href="/media"
            className="inline-flex min-h-[40px] items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-4 py-2 text-sm font-medium text-slate-100 hover:bg-slate-700"
          >
            <Film className="h-4 w-4" aria-hidden="true" />
            Import Video
          </Link>
        </div>
      </div>

      {error && (
        <Card className="border-rose-500/40 bg-rose-500/10 text-sm text-rose-200" role="alert">
          {error}
        </Card>
      )}

      <section aria-label="Workspace summary metrics" className="grid gap-4 sm:grid-cols-3">
        <Card>
          <div className="flex items-center justify-between text-slate-400">
            <span className="text-xs font-medium uppercase tracking-wider">Content Projects</span>
            <FolderKanban className="h-4 w-4 text-sky-400" aria-hidden="true" />
          </div>
          <p className="mt-3 text-3xl font-bold text-slate-50" data-testid="overview-projects-count">
            {loading ? "—" : (data?.total_projects ?? 0)}
          </p>
          <p className="mt-1 text-xs text-slate-400">Active local creator concepts</p>
        </Card>

        <Card>
          <div className="flex items-center justify-between text-slate-400">
            <span className="text-xs font-medium uppercase tracking-wider">Imported Videos</span>
            <Film className="h-4 w-4 text-sky-400" aria-hidden="true" />
          </div>
          <p className="mt-3 text-3xl font-bold text-slate-50" data-testid="overview-videos-count">
            {loading ? "—" : (data?.total_imported_videos ?? 0)}
          </p>
          <p className="mt-1 text-xs text-slate-400">Verified SHA-256 MP4/MOV exports</p>
        </Card>

        <Card>
          <div className="flex items-center justify-between text-slate-400">
            <span className="text-xs font-medium uppercase tracking-wider">Production Hours</span>
            <Clock className="h-4 w-4 text-sky-400" aria-hidden="true" />
          </div>
          <p className="mt-3 text-3xl font-bold text-slate-50" data-testid="overview-hours-count">
            {loading ? "—" : `${(data?.total_production_hours ?? 0).toFixed(2)}h`}
          </p>
          <p className="mt-1 text-xs text-slate-400">
            {data?.weekly_budget_hours
              ? `Weekly target cap: ${data.weekly_budget_hours.toFixed(1)}h/wk`
              : "Deduplicated across edit versions"}
          </p>
        </Card>
      </section>

      {!loading && data && data.total_projects === 0 ? (
        <Card className="border-sky-500/30 bg-slate-900/90">
          <div className="flex items-start gap-3">
            <Sparkles className="mt-1 h-5 w-5 shrink-0 text-sky-400" aria-hidden="true" />
            <div className="space-y-3">
              <div>
                <h2 className="text-base font-semibold text-slate-50">
                  Welcome to ContentIQ Lab — Start Your First Local Review
                </h2>
                <p className="mt-1 text-sm text-slate-300">
                  Your workspace is currently empty. No synthetic metrics are shown until you create a project and import real media or logs.
                </p>
              </div>
              <ol className="list-inside list-decimal space-y-1.5 text-sm text-slate-300">
                <li>
                  Set your goal & weekly time cap in{" "}
                  <Link href="/profile" className="text-sky-300 underline hover:text-sky-200">
                    Creator Profile
                  </Link>
                  .
                </li>
                <li>
                  Create a project in{" "}
                  <Link href="/library" className="text-sky-300 underline hover:text-sky-200">
                    Content Library
                  </Link>
                  .
                </li>
                <li>
                  Import a DaVinci Resolve <code>.mp4</code> or <code>.mov</code> export to verify checksums, inspect metadata, and log production time.
                </li>
              </ol>
            </div>
          </div>
        </Card>
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-slate-50">Recent Projects</h2>
              <Link href="/library" className="text-xs font-medium text-sky-300 hover:text-sky-200">
                View all →
              </Link>
            </div>
            <ul className="space-y-2.5">
              {(data?.recent_projects ?? []).map((proj) => (
                <li key={proj.id}>
                  <Link
                    href={`/projects/${proj.id}`}
                    className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/60 p-3 hover:border-slate-700 hover:bg-slate-800/50"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-slate-100">{proj.title}</p>
                      <p className="text-xs text-slate-400">
                        {proj.topic_tag} • {proj.imported_video_count} video(s) •{" "}
                        {proj.total_production_hours.toFixed(2)}h
                      </p>
                    </div>
                    <ArrowRight className="h-4 w-4 shrink-0 text-slate-400" aria-hidden="true" />
                  </Link>
                </li>
              ))}
            </ul>
          </Card>

          <Card className="space-y-4">
            <h2 className="text-base font-semibold text-slate-50">Recent Activity</h2>
            {(data?.recent_activity ?? []).length === 0 ? (
              <p className="text-xs text-slate-400">No recorded database activity yet.</p>
            ) : (
              <ul className="space-y-2.5">
                {data?.recent_activity.map((act, idx) => (
                  <li
                    key={`${act.kind}-${act.occurred_at}-${idx}`}
                    className="flex items-start justify-between gap-3 rounded-lg border border-slate-800/80 bg-slate-950/50 p-3 text-xs"
                  >
                    <div className="space-y-1">
                      <Badge tone={act.kind === "time_log" ? "accent" : "neutral"}>
                        {act.kind === "time_log" ? "Time Log" : "Project"}
                      </Badge>
                      <p className="text-slate-200">{act.summary}</p>
                    </div>
                    <span className="shrink-0 font-mono text-[11px] text-slate-400">
                      {new Date(act.occurred_at).toLocaleDateString()}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
