"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft, GitBranchPlus, Save, Trash2 } from "lucide-react";
import {
  api,
  ApiError,
  type DeletePreviewResponse,
  type EditVersion,
  type LanguageCode,
  type ProjectDetail,
} from "@/lib/api";
import { Badge, Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { MediaWorkspace } from "@/components/MediaWorkspace";
import { TechnicalAnalysisPanel } from "@/components/TechnicalAnalysisPanel";
import { TranscriptWorkspace } from "@/components/TranscriptWorkspace";
import { HookDiagnosticsPanel } from "@/components/HookDiagnosticsPanel";
import { PublicationsPanel } from "@/components/PublicationsPanel";
import { TimeTrackerPanel } from "@/components/TimeTrackerPanel";

export default function ProjectDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const dialogRef = useRef<HTMLDialogElement | null>(null);

  const [project, setProject] = useState<ProjectDetail | null>(null);
  const [selectedEditId, setSelectedEditId] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [title, setTitle] = useState("");
  const [topicTag, setTopicTag] = useState("");
  const [language, setLanguage] = useState<LanguageCode>("hinglish");
  const [description, setDescription] = useState("");
  const [savingMeta, setSavingMeta] = useState(false);
  const [saveNotice, setSaveNotice] = useState<string | null>(null);

  const [deletePreview, setDeletePreview] = useState<DeletePreviewResponse | null>(null);
  const [confirmText, setConfirmText] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [playerTimeSec, setPlayerTimeSec] = useState(0);
  const [seekSignal, setSeekSignal] = useState<{ sec: number; token: number } | null>(null);
  const [hookRefreshToken, setHookRefreshToken] = useState(0);

  const loadProject = useCallback(async () => {
    setLoading(true);
    try {
      const detail = await api.getProject(params.id);
      setProject(detail);
      setTitle(detail.title);
      setTopicTag(detail.topic_tag);
      setLanguage(detail.primary_language);
      setDescription(detail.description ?? "");
      setSelectedEditId((prev) =>
        prev && detail.edits.some((e) => e.id === prev)
          ? prev
          : (detail.edits[detail.edits.length - 1]?.id ?? ""),
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load project.");
    } finally {
      setLoading(false);
    }
  }, [params.id]);

  useEffect(() => {
    void loadProject();
  }, [loadProject]);

  async function handleSaveProject(e: React.FormEvent) {
    e.preventDefault();
    if (!project) return;
    setSavingMeta(true);
    setSaveNotice(null);
    setError(null);
    try {
      const updated = await api.updateProject(project.id, {
        title: title.trim(),
        topic_tag: topicTag.trim(),
        primary_language: language,
        description: description.trim() || null,
      });
      setProject((prev) => (prev ? { ...prev, ...updated } : prev));
      setSaveNotice("Project details saved.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save project.");
    } finally {
      setSavingMeta(false);
    }
  }

  async function handleCreateNewEdit() {
    if (!project) return;
    setError(null);
    try {
      const latest = project.edits[project.edits.length - 1];
      const created = await api.createEdit(project.id, {
        parent_edit_id: latest?.id ?? null,
        notes: "Follow-up edit iteration",
      });
      setProject((prev) => (prev ? { ...prev, edits: [...prev.edits, created] } : prev));
      setSelectedEditId(created.id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create new edit version.");
    }
  }

  function handleEditMediaUpdated(updatedEdit: EditVersion) {
    setProject((prev) =>
      prev
        ? {
            ...prev,
            edits: prev.edits.map((ed) => (ed.id === updatedEdit.id ? updatedEdit : ed)),
          }
        : prev,
    );
  }

  function handleEditEffortUpdated(editId: string, newMinutes: number) {
    setProject((prev) =>
      prev
        ? {
            ...prev,
            edits: prev.edits.map((ed) =>
              ed.id === editId
                ? {
                    ...ed,
                    logged_production_minutes: newMinutes,
                    logged_production_hours: Number((newMinutes / 60).toFixed(2)),
                  }
                : ed,
            ),
          }
        : prev,
    );
  }

  async function openDeleteModal() {
    if (!project) return;
    setError(null);
    setConfirmText("");
    try {
      const preview = await api.previewDeleteProject(project.id);
      setDeletePreview(preview);
      dialogRef.current?.showModal();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load delete preview.");
    }
  }

  async function executeDelete() {
    if (!project) return;
    setDeleting(true);
    try {
      await api.deleteProject(project.id, project.slug);
      dialogRef.current?.close();
      router.push("/library");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete project.");
      setDeleting(false);
    }
  }

  if (loading) {
    return <Card className="text-sm text-slate-400">Loading project workspace...</Card>;
  }

  if (!project) {
    return (
      <Card className="space-y-3">
        <p className="text-sm text-rose-300">{error ?? "Project not found."}</p>
        <Link href="/library" className="text-sm text-sky-300 underline">
          ← Back to Content Library
        </Link>
      </Card>
    );
  }

  const activeEdit = project.edits.find((e) => e.id === selectedEditId) ?? project.edits[0];
  const expectedPhrase = `DELETE ${project.slug}`;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <Link
            href="/library"
            className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-slate-200"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Content Library
          </Link>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-bold tracking-tight text-slate-50">{project.title}</h1>
            <Badge tone="neutral">{project.slug}</Badge>
          </div>
        </div>

        <Button variant="danger" size="sm" onClick={openDeleteModal}>
          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
          Delete Project
        </Button>
      </div>

      <Card className="space-y-4">
        <h2 className="text-base font-semibold text-slate-50">Project Metadata</h2>
        <form onSubmit={handleSaveProject} className="grid gap-4 sm:grid-cols-12">
          <div className="sm:col-span-5">
            <label htmlFor="edit-proj-title" className="mb-1 block text-xs font-medium text-slate-300">
              Title
            </label>
            <input
              id="edit-proj-title"
              type="text"
              required
              value={title}
              onChange={(ev) => setTitle(ev.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            />
          </div>
          <div className="sm:col-span-3">
            <label htmlFor="edit-proj-topic" className="mb-1 block text-xs font-medium text-slate-300">
              Topic Tag
            </label>
            <input
              id="edit-proj-topic"
              type="text"
              required
              value={topicTag}
              onChange={(ev) => setTopicTag(ev.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            />
          </div>
          <div className="sm:col-span-2">
            <label htmlFor="edit-proj-lang" className="mb-1 block text-xs font-medium text-slate-300">
              Language
            </label>
            <select
              id="edit-proj-lang"
              value={language}
              onChange={(ev) => setLanguage(ev.target.value as LanguageCode)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            >
              <option value="en">English</option>
              <option value="hi">Hindi</option>
              <option value="hinglish">Hinglish</option>
            </select>
          </div>
          <div className="flex items-end sm:col-span-2">
            <Button type="submit" disabled={savingMeta} className="w-full">
              <Save className="h-4 w-4" aria-hidden="true" />
              {savingMeta ? "Saving..." : "Save"}
            </Button>
          </div>
          <div className="sm:col-span-12">
            <label htmlFor="edit-proj-desc" className="mb-1 block text-xs font-medium text-slate-300">
              Description
            </label>
            <input
              id="edit-proj-desc"
              type="text"
              value={description}
              onChange={(ev) => setDescription(ev.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            />
          </div>
        </form>
        {saveNotice && (
          <p role="status" aria-live="polite" className="text-xs text-emerald-300">
            {saveNotice}
          </p>
        )}
        {error && (
          <p role="alert" className="text-xs text-rose-300">
            {error}
          </p>
        )}
      </Card>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2" role="tablist" aria-label="Edit versions">
          {project.edits.map((ed) => (
            <button
              key={ed.id}
              type="button"
              role="tab"
              aria-selected={activeEdit?.id === ed.id}
              onClick={() => setSelectedEditId(ed.id)}
              className={`min-h-[38px] rounded-lg border px-3.5 py-1.5 text-xs font-semibold cursor-pointer ${
                activeEdit?.id === ed.id
                  ? "border-sky-400 bg-sky-400/15 text-sky-200"
                  : "border-slate-800 bg-slate-900 text-slate-300 hover:bg-slate-800"
              }`}
            >
              Edit v{ed.version_number} ({ed.logged_production_hours.toFixed(2)}h)
            </button>
          ))}
        </div>
        <Button variant="secondary" size="sm" onClick={handleCreateNewEdit}>
          <GitBranchPlus className="h-3.5 w-3.5" aria-hidden="true" />
          New Edit Version
        </Button>
      </div>

      {activeEdit && (
        <div className="space-y-6">
          <nav
            aria-label="Studio sections"
            className="flex flex-wrap items-center gap-2 text-xs text-slate-300"
          >
            <a
              href="#technical-qc"
              className="rounded-md border border-slate-800 bg-slate-900 px-3 py-1.5 hover:border-sky-400/50 hover:text-sky-200"
            >
              Technical QC
            </a>
            <a
              href="#transcript-workspace"
              className="rounded-md border border-slate-800 bg-slate-900 px-3 py-1.5 hover:border-sky-400/50 hover:text-sky-200"
            >
              Transcript &amp; Speech
            </a>
            <a
              href="#hook-diagnostics"
              className="rounded-md border border-slate-800 bg-slate-900 px-3 py-1.5 hover:border-sky-400/50 hover:text-sky-200"
            >
              Opening Hooks
            </a>
            <a
              href="#publications-panel"
              className="rounded-md border border-slate-800 bg-slate-900 px-3 py-1.5 hover:border-sky-400/50 hover:text-sky-200"
            >
              Publications &amp; Snapshots
            </a>
          </nav>
          <MediaWorkspace
            edit={activeEdit}
            onMediaUpdated={handleEditMediaUpdated}
            seekSignal={seekSignal}
            onTimeUpdateSeconds={setPlayerTimeSec}
          />
          <div id="technical-qc">
            <TechnicalAnalysisPanel
              edit={activeEdit}
              currentTimeSec={playerTimeSec}
              onSeekToSeconds={(sec) =>
                setSeekSignal((prev) => ({ sec, token: (prev?.token ?? 0) + 1 }))
              }
            />
          </div>
          <TranscriptWorkspace
            edit={activeEdit}
            currentTimeSec={playerTimeSec}
            onSeekToSeconds={(sec) =>
              setSeekSignal((prev) => ({ sec, token: (prev?.token ?? 0) + 1 }))
            }
            onTranscriptChanged={() => setHookRefreshToken((t) => t + 1)}
          />
          <HookDiagnosticsPanel
            edit={activeEdit}
            refreshToken={hookRefreshToken}
            onSeekToSeconds={(sec) =>
              setSeekSignal((prev) => ({ sec, token: (prev?.token ?? 0) + 1 }))
            }
          />
          <PublicationsPanel edit={activeEdit} />
          <TimeTrackerPanel
            edit={activeEdit}
            onEffortChanged={(mins) => handleEditEffortUpdated(activeEdit.id, mins)}
          />
        </div>
      )}

      {/* Native <dialog> modal without role="dialog" / aria-modal per Modern Web Guidance */}
      <dialog
        ref={dialogRef}
        aria-labelledby="delete-dialog-title"
        className="m-auto w-full max-w-md rounded-xl border border-slate-700 bg-slate-900 p-6 text-slate-100 shadow-2xl"
      >
        <h1 id="delete-dialog-title" className="text-lg font-bold text-slate-50">
          Delete Project Permanently?
        </h1>
        <p className="mt-2 text-xs leading-relaxed text-slate-300">
          This removes the project, all edit versions, time logs, and application-managed copies/caches.
          Creator reference files outside managed storage are never deleted.
        </p>

        {deletePreview && (
          <ul className="mt-3 space-y-1 rounded-lg border border-slate-800 bg-slate-950 p-3 text-xs text-slate-300">
            <li>Edit versions: {deletePreview.impact.edit_versions}</li>
            <li>Time logs: {deletePreview.impact.time_logs}</li>
            <li>Technical observations: {deletePreview.impact.observations}</li>
            <li>Publications: {deletePreview.impact.publications ?? 0}</li>
            <li>Metric snapshots: {deletePreview.impact.metric_snapshots ?? 0}</li>
            <li>Managed cache bytes: {deletePreview.impact.derived_cache_bytes}</li>
          </ul>
        )}

        <div className="mt-4 space-y-1.5">
          <label htmlFor="confirm-delete-input" className="block text-xs font-medium text-slate-200">
            Type <code className="rounded bg-slate-800 px-1.5 py-0.5 text-rose-300">{expectedPhrase}</code> to confirm
          </label>
          <input
            id="confirm-delete-input"
            type="text"
            value={confirmText}
            onChange={(ev) => setConfirmText(ev.target.value)}
            placeholder={expectedPhrase}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
          />
        </div>

        <div className="mt-5 flex justify-end gap-2">
          <Button
            variant="secondary"
            autoFocus
            onClick={() => dialogRef.current?.close()}
          >
            Cancel
          </Button>
          <Button
            variant="danger"
            disabled={deleting || confirmText !== expectedPhrase}
            onClick={executeDelete}
          >
            {deleting ? "Deleting..." : "Confirm Delete"}
          </Button>
        </div>
      </dialog>
    </div>
  );
}
