"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { api, ApiError, type CreatorProfile, type EditVersion, type Project, type ProjectDetail } from "@/lib/api";
import { Badge, Card } from "@/components/ui/card";
import { TimeTrackerPanel } from "@/components/TimeTrackerPanel";

export default function TimeTrackerPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [profile, setProfile] = useState<CreatorProfile | null>(null);
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [detail, setDetail] = useState<ProjectDetail | null>(null);
  const [selectedEditId, setSelectedEditId] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.listProjects("personal"), api.getProfile()])
      .then(([projRes, prof]) => {
        setProjects(projRes.items);
        setProfile(prof);
        if (projRes.items[0]) setSelectedProjectId(projRes.items[0].id);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load tracker."))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedProjectId) return;
    api
      .getProject(selectedProjectId)
      .then((d) => {
        setDetail(d);
        setSelectedEditId(d.edits[d.edits.length - 1]?.id ?? "");
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load edit versions."));
  }, [selectedProjectId]);

  const activeEdit: EditVersion | undefined =
    detail?.edits.find((e) => e.id === selectedEditId) ?? detail?.edits[0];

  const totalHoursAll = projects.reduce((sum, p) => sum + p.total_production_hours, 0);
  const budget = profile?.weekly_budget_hours ?? 6.0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-50">Production Time Tracker</h1>
          <p className="mt-1 text-sm text-slate-400">
            Track research, scriptwriting, recording, editing, cover, publishing, and other production effort per edit version.
          </p>
        </div>
        <Badge tone={totalHoursAll > budget ? "warn" : "success"}>
          Logged: {totalHoursAll.toFixed(2)}h / {budget.toFixed(1)}h weekly cap
        </Badge>
      </div>

      {error && (
        <Card className="border-rose-500/40 bg-rose-500/10 text-xs text-rose-200" role="alert">
          {error}
        </Card>
      )}

      {loading ? (
        <Card className="text-sm text-slate-400">Loading time tracker...</Card>
      ) : projects.length === 0 ? (
        <Card className="space-y-2 text-sm text-slate-300">
          <p>Create a project first to record production time.</p>
          <Link href="/library" className="inline-block text-sky-300 underline">
            Go to Content Library →
          </Link>
        </Card>
      ) : (
        <>
          <Card className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="tt-select-project" className="mb-1 block text-xs font-medium text-slate-300">
                Project
              </label>
              <select
                id="tt-select-project"
                value={selectedProjectId}
                onChange={(ev) => setSelectedProjectId(ev.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-100"
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title} ({p.total_production_hours.toFixed(2)}h)
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="tt-select-edit" className="mb-1 block text-xs font-medium text-slate-300">
                Edit Version
              </label>
              <select
                id="tt-select-edit"
                value={selectedEditId}
                onChange={(ev) => setSelectedEditId(ev.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-100"
              >
                {(detail?.edits ?? []).map((ed) => (
                  <option key={ed.id} value={ed.id}>
                    Edit v{ed.version_number} ({ed.logged_production_hours.toFixed(2)}h)
                  </option>
                ))}
              </select>
            </div>
          </Card>

          {activeEdit && (
            <TimeTrackerPanel
              edit={activeEdit}
              onEffortChanged={(mins) => {
                setDetail((prev) =>
                  prev
                    ? {
                        ...prev,
                        edits: prev.edits.map((e) =>
                          e.id === activeEdit.id
                            ? {
                                ...e,
                                logged_production_minutes: mins,
                                logged_production_hours: Number((mins / 60).toFixed(2)),
                              }
                            : e,
                        ),
                      }
                    : prev,
                );
                api.listProjects("personal").then((r) => setProjects(r.items)).catch(() => {});
              }}
            />
          )}
        </>
      )}
    </div>
  );
}
