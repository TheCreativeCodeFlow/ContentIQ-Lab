"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { api, ApiError, type EditVersion, type Project, type ProjectDetail } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { MediaWorkspace } from "@/components/MediaWorkspace";

export default function MediaPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [detail, setDetail] = useState<ProjectDetail | null>(null);
  const [selectedEditId, setSelectedEditId] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listProjects("personal")
      .then((res) => {
        setProjects(res.items);
        if (res.items[0]) {
          setSelectedProjectId(res.items[0].id);
        }
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load projects."))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedProjectId) {
      setDetail(null);
      setSelectedEditId("");
      return;
    }
    api
      .getProject(selectedProjectId)
      .then((d) => {
        setDetail(d);
        setSelectedEditId(d.edits[d.edits.length - 1]?.id ?? "");
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load project edits."));
  }, [selectedProjectId]);

  const activeEdit: EditVersion | undefined =
    detail?.edits.find((e) => e.id === selectedEditId) ?? detail?.edits[0];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-50">Video Import & Preview</h1>
        <p className="mt-1 text-sm text-slate-400">
          Import DaVinci Resolve .mp4 or .mov exports, verify SHA-256 checksums, and scrub playback locally.
        </p>
      </div>

      {error && (
        <Card className="border-rose-500/40 bg-rose-500/10 text-xs text-rose-200" role="alert">
          {error}
        </Card>
      )}

      {loading ? (
        <Card className="text-sm text-slate-400">Loading workspace...</Card>
      ) : projects.length === 0 ? (
        <Card className="space-y-2 text-sm text-slate-300">
          <p>No projects available yet. Create a content project before importing a video.</p>
          <Link href="/library" className="inline-block text-sky-300 underline">
            Go to Content Library →
          </Link>
        </Card>
      ) : (
        <>
          <Card className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="media-select-project" className="mb-1 block text-xs font-medium text-slate-300">
                Select Project
              </label>
              <select
                id="media-select-project"
                value={selectedProjectId}
                onChange={(ev) => setSelectedProjectId(ev.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-100"
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title} ({p.topic_tag})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="media-select-edit" className="mb-1 block text-xs font-medium text-slate-300">
                Select Edit Version
              </label>
              <select
                id="media-select-edit"
                value={selectedEditId}
                onChange={(ev) => setSelectedEditId(ev.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-100"
              >
                {(detail?.edits ?? []).map((ed) => (
                  <option key={ed.id} value={ed.id}>
                    Edit v{ed.version_number} {ed.original_filename ? `(${ed.original_filename})` : "(no media)"}
                  </option>
                ))}
              </select>
            </div>
          </Card>

          {activeEdit && (
            <MediaWorkspace
              edit={activeEdit}
              onMediaUpdated={(updated) =>
                setDetail((prev) =>
                  prev
                    ? { ...prev, edits: prev.edits.map((e) => (e.id === updated.id ? updated : e)) }
                    : prev,
                )
              }
            />
          )}
        </>
      )}
    </div>
  );
}
