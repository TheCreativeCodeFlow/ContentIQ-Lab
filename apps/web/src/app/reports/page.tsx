"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Download, FileText, ShieldCheck } from "lucide-react";
import { api, ApiError, type Project } from "@/lib/api";
import { Badge, Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

function downloadTextFile(filename: string, content: string, mimeType: string) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export default function PortableReportsPage() {
  const [workspace, setWorkspace] = useState<"personal" | "demo">("personal");
  const [reportScope, setReportScope] = useState<"project" | "weekly">("weekly");
  const [format, setFormat] = useState<"markdown" | "json">("markdown");
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState<string>("");
  const [weekStart, setWeekStart] = useState<string>("2026-12-14");
  const [timezone, setTimezone] = useState<string>("UTC");

  const [previewText, setPreviewText] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadProjects = useCallback(async () => {
    try {
      const res = await api.listProjects(workspace);
      setProjects(res.items);
      if (res.items.length > 0 && !res.items.some((p) => p.id === projectId)) {
        setProjectId(res.items[0].id);
      } else if (res.items.length === 0) {
        setProjectId("");
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load project list.");
    }
  }, [workspace, projectId]);

  useEffect(() => {
    void loadProjects();
  }, [loadProjects]);

  const handleGeneratePreview = async () => {
    setLoading(true);
    setError(null);
    try {
      if (reportScope === "project") {
        if (!projectId) {
          setError("Select a content project first.");
          return;
        }
        if (format === "markdown") {
          const md = await api.getProjectReportMarkdown(projectId, false);
          setPreviewText(md);
        } else {
          const obj = await api.getProjectReportJson(projectId, false);
          setPreviewText(JSON.stringify(obj, null, 2));
        }
      } else if (format === "markdown") {
        const md = await api.getWeeklyReportMarkdown(weekStart, workspace, timezone, false);
        setPreviewText(md);
      } else {
        const obj = await api.getWeeklyReportJson(weekStart, workspace, timezone, false);
        setPreviewText(JSON.stringify(obj, null, 2));
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to export report.");
    } finally {
      setLoading(false);
    }
  };

  const handleDownload = () => {
    if (!previewText) return;
    const ext = format === "markdown" ? "md" : "json";
    const mime = format === "markdown" ? "text/markdown;charset=utf-8" : "application/json;charset=utf-8";
    const name =
      reportScope === "project"
        ? `contentiq-project-${projectId}.${ext}`
        : `contentiq-weekly-${weekStart}.${ext}`;
    downloadTextFile(name, previewText, mime);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <FileText className="h-5 w-5 text-sky-400" aria-hidden="true" />
            <h1 className="text-2xl font-bold tracking-tight text-slate-50">
              Portable Reports (Markdown &amp; JSON)
            </h1>
          </div>
          <p className="mt-1 text-sm text-slate-300">
            Generate offline, HTML-escaped, sanitized project and weekly review exports with zero
            outbound network calls or private disk path leaks.
          </p>
        </div>

        <Badge tone="success">
          <ShieldCheck className="mr-1 inline h-3.5 w-3.5" /> Sanitized &amp; 0 Outbound Calls
        </Badge>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-500/40 bg-rose-950/40 px-4 py-3 text-sm text-rose-200"
        >
          {error}
        </div>
      )}

      <Card className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label htmlFor="rep-ws" className="block text-xs font-medium text-slate-300">
              Workspace
            </label>
            <select
              id="rep-ws"
              value={workspace}
              onChange={(e) => setWorkspace(e.target.value as "personal" | "demo")}
              className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
            >
              <option value="personal">Personal Workspace</option>
              <option value="demo">Synthetic Demo</option>
            </select>
          </div>

          <div>
            <label htmlFor="rep-scope" className="block text-xs font-medium text-slate-300">
              Report Scope
            </label>
            <select
              id="rep-scope"
              value={reportScope}
              onChange={(e) => setReportScope(e.target.value as "project" | "weekly")}
              className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
            >
              <option value="weekly">Weekly Review Report</option>
              <option value="project">Single Project Audit</option>
            </select>
          </div>

          {reportScope === "project" ? (
            <div>
              <label htmlFor="rep-proj" className="block text-xs font-medium text-slate-300">
                Project
              </label>
              <select
                id="rep-proj"
                value={projectId}
                onChange={(e) => setProjectId(e.target.value)}
                className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
              >
                {projects.length === 0 && <option value="">No projects found</option>}
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title}
                  </option>
                ))}
              </select>
            </div>
          ) : (
            <div>
              <label htmlFor="rep-week" className="block text-xs font-medium text-slate-300">
                Week Start &amp; TZ
              </label>
              <div className="mt-1 flex gap-2">
                <input
                  id="rep-week"
                  type="date"
                  value={weekStart}
                  onChange={(e) => setWeekStart(e.target.value)}
                  className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-2 text-sm text-slate-100"
                />
                <select
                  aria-label="Report timezone"
                  value={timezone}
                  onChange={(e) => setTimezone(e.target.value)}
                  className="min-h-[40px] rounded-lg border border-slate-700 bg-slate-950 px-2 text-sm text-slate-100"
                >
                  <option value="UTC">UTC</option>
                  <option value="Asia/Kolkata">Asia/Kolkata</option>
                </select>
              </div>
            </div>
          )}

          <div>
            <label htmlFor="rep-fmt" className="block text-xs font-medium text-slate-300">
              Export Format
            </label>
            <select
              id="rep-fmt"
              value={format}
              onChange={(e) => setFormat(e.target.value as "markdown" | "json")}
              className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
            >
              <option value="markdown">Markdown (.md)</option>
              <option value="json">Structured JSON (.json)</option>
            </select>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button type="button" onClick={handleGeneratePreview} disabled={loading}>
            {loading ? "Exporting..." : "Generate Report"}
          </Button>
          <Button
            type="button"
            variant="secondary"
            disabled={!previewText}
            onClick={handleDownload}
          >
            <Download className="mr-1.5 h-4 w-4" aria-hidden="true" />
            Download {format === "markdown" ? ".md" : ".json"}
          </Button>
        </div>
      </Card>

      <Card className="space-y-2">
        <h2 className="text-sm font-semibold text-slate-200">Report Output Preview</h2>
        <pre
          tabIndex={0}
          aria-label="Report output preview"
          className="max-h-[480px] overflow-auto rounded-lg border border-slate-800 bg-slate-950 p-4 font-mono text-xs leading-relaxed text-slate-200 whitespace-pre-wrap focus:outline-none focus:ring-2 focus:ring-sky-400"
        >
          {previewText || "Click 'Generate Report' to render a portable sanitized preview."}
        </pre>
      </Card>
    </div>
  );
}
