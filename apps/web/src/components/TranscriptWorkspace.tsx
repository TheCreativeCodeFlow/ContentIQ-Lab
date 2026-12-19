"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  Download,
  FileText,
  History,
  Languages,
  Loader2,
  PlayCircle,
  RefreshCw,
  RotateCcw,
  Save,
  Search,
  Square,
  XCircle,
} from "lucide-react";
import {
  api,
  ApiError,
  type AnalysisJob,
  type EditVersion,
  type SpeechAnalyticsResponse,
  type TranscriptResponse,
  type TranscriptRevision,
  type WhisperLanguageMode,
  type WhisperModelName,
} from "@/lib/api";
import { formatTimestampMs } from "@/lib/utils";
import { Badge, Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export function TranscriptWorkspace({
  edit,
  currentTimeSec,
  onSeekToSeconds,
  onTranscriptChanged,
}: {
  edit: EditVersion;
  currentTimeSec: number;
  onSeekToSeconds: (sec: number) => void;
  onTranscriptChanged?: () => void;
}) {
  const [latestJob, setLatestJob] = useState<AnalysisJob | null>(null);
  const [transcript, setTranscript] = useState<TranscriptResponse | null>(null);
  const [speech, setSpeech] = useState<SpeechAnalyticsResponse | null>(null);
  const [revisions, setRevisions] = useState<TranscriptRevision[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Generation settings
  const [languageMode, setLanguageMode] = useState<WhisperLanguageMode>("auto");
  const [modelName, setModelName] = useState<WhisperModelName>("small");
  const [domainPrompt, setDomainPrompt] = useState("");

  // Editor & search state
  const [searchQuery, setSearchQuery] = useState("");
  const [showRawDiff, setShowRawDiff] = useState(false);
  const [showRevisions, setShowRevisions] = useState(false);
  const [showFormulas, setShowFormulas] = useState(false);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [savingSegmentId, setSavingSegmentId] = useState<string | null>(null);
  const [copiedNotice, setCopiedNotice] = useState(false);

  const loadWorkspace = useCallback(async () => {
    try {
      const jobsResp = await api.listEditJobs(edit.id, 10, 0, "transcribe");
      setLatestJob(jobsResp.items[0] ?? null);

      try {
        const tx = await api.getTranscript(edit.id);
        setTranscript(tx);
        setDrafts((prev) => {
          const next: Record<string, string> = {};
          for (const seg of tx.segments) {
            // Preserve unsaved local edits if segment text has not changed underneath
            next[seg.id] = prev[seg.id] !== undefined && prev[seg.id] !== seg.edited_text
              ? prev[seg.id]
              : seg.edited_text;
          }
          return next;
        });
        try {
          const sa = await api.getSpeechAnalytics(edit.id);
          setSpeech(sa);
        } catch (err) {
          if (err instanceof ApiError && err.status === 404) setSpeech(null);
        }
        try {
          const revs = await api.listTranscriptRevisions(edit.id);
          setRevisions(revs);
        } catch {
          setRevisions([]);
        }
      } catch (err) {
        if (err instanceof ApiError && err.status === 404) {
          setTranscript(null);
          setSpeech(null);
          setRevisions([]);
        } else {
          throw err;
        }
      }
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load transcription state.");
    } finally {
      setLoading(false);
    }
  }, [edit.id]);

  useEffect(() => {
    setLoading(true);
    setDrafts({});
    void loadWorkspace();
  }, [loadWorkspace, edit.file_sha256]);

  const isJobActive =
    latestJob?.status === "queued" || latestJob?.status === "running";

  // Poll genuine whisper worker job status only while queued/running
  useEffect(() => {
    if (!isJobActive || !latestJob) return;
    const timer = window.setInterval(() => {
      void (async () => {
        try {
          const prog = await api.getJobProgress(latestJob.id);
          setLatestJob((prev) =>
            prev
              ? {
                  ...prev,
                  status: prog.status,
                  progress_pct: prog.progress_pct,
                  progress_stage: prog.progress_stage,
                  cancel_requested: prog.cancel_requested,
                  error_code: prog.error_code,
                  error_message: prog.error_message,
                }
              : prev,
          );
          if (
            prog.status !== "queued" &&
            prog.status !== "running"
          ) {
            await loadWorkspace();
            onTranscriptChanged?.();
          }
        } catch {
          // Next poll cycle will recover cleanly
        }
      })();
    }, 1000);
    return () => window.clearInterval(timer);
  }, [isJobActive, latestJob, loadWorkspace, onTranscriptChanged]);

  const dirtySegmentIds = useMemo(() => {
    if (!transcript) return new Set<string>();
    const dirty = new Set<string>();
    for (const seg of transcript.segments) {
      const draft = drafts[seg.id];
      if (draft !== undefined && draft.trim() !== seg.edited_text.trim()) {
        dirty.add(seg.id);
      }
    }
    return dirty;
  }, [transcript, drafts]);

  // Warn before accidental browser navigation/unload when unsaved edits exist
  useEffect(() => {
    if (dirtySegmentIds.size === 0) return;
    const handler = (ev: BeforeUnloadEvent) => {
      ev.preventDefault();
      ev.returnValue = "";
    };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [dirtySegmentIds.size]);

  const currentMs = Math.round(currentTimeSec * 1000);

  const visibleSegments = useMemo(() => {
    if (!transcript) return [];
    const q = searchQuery.trim().toLowerCase();
    if (!q) return transcript.segments;
    return transcript.segments.filter(
      (s) =>
        s.edited_text.toLowerCase().includes(q) ||
        s.raw_asr_text.toLowerCase().includes(q),
    );
  }, [transcript, searchQuery]);

  async function handleStartTranscription() {
    setBusyAction(true);
    setError(null);
    setNotice(null);
    try {
      const job = await api.startTranscription(edit.id, {
        language_mode: languageMode,
        model_name: modelName,
        domain_prompt: domainPrompt.trim() || null,
      });
      setLatestJob(job);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to start transcription.");
    } finally {
      setBusyAction(false);
    }
  }

  async function handleCancelJob() {
    if (!latestJob) return;
    setBusyAction(true);
    setError(null);
    try {
      const updated = await api.cancelJob(latestJob.id);
      setLatestJob(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to cancel transcription.");
    } finally {
      setBusyAction(false);
    }
  }

  async function handleRetryJob() {
    if (!latestJob) return;
    setBusyAction(true);
    setError(null);
    try {
      const updated = await api.retryJob(latestJob.id);
      setLatestJob(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to retry transcription.");
    } finally {
      setBusyAction(false);
    }
  }

  async function handleSaveSegment(segmentId: string) {
    if (!transcript) return;
    const textVal = (drafts[segmentId] ?? "").trim();
    if (!textVal) {
      setError("Transcript segment text cannot be empty.");
      return;
    }
    setSavingSegmentId(segmentId);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.updateTranscriptSegment(segmentId, {
        edited_text: textVal,
        is_human_verified: true,
        expected_revision: transcript.current_revision,
      });
      setTranscript(updated);
      setDrafts((prev) => ({ ...prev, [segmentId]: textVal }));
      const revs = await api.listTranscriptRevisions(edit.id);
      setRevisions(revs);
      setNotice(`Saved segment edit (Revision #${updated.current_revision}). Dependent speech & hook metrics marked outdated.`);
      onTranscriptChanged?.();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save transcript edit.");
    } finally {
      setSavingSegmentId(null);
    }
  }

  async function handleRestoreRevision(revNumber: number) {
    setBusyAction(true);
    setError(null);
    setNotice(null);
    try {
      const restored = await api.restoreTranscriptRevision(edit.id, revNumber);
      setTranscript(restored);
      const resetDrafts: Record<string, string> = {};
      for (const s of restored.segments) resetDrafts[s.id] = s.edited_text;
      setDrafts(resetDrafts);
      const revs = await api.listTranscriptRevisions(edit.id);
      setRevisions(revs);
      setNotice(`Restored Revision #${revNumber} into new Revision #${restored.current_revision}.`);
      onTranscriptChanged?.();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to restore revision.");
    } finally {
      setBusyAction(false);
    }
  }

  async function handleMarkReviewed() {
    setBusyAction(true);
    setError(null);
    try {
      const reviewed = await api.markTranscriptReviewed(edit.id, true);
      setTranscript(reviewed);
      const revs = await api.listTranscriptRevisions(edit.id);
      setRevisions(revs);
      setNotice("Transcript marked as human-reviewed.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to mark transcript reviewed.");
    } finally {
      setBusyAction(false);
    }
  }

  async function handleReanalyseAll() {
    setBusyAction(true);
    setError(null);
    setNotice(null);
    try {
      const [sa] = await Promise.all([
        api.computeSpeechAnalytics(edit.id),
        api.analyzeHooks(edit.id),
      ]);
      setSpeech(sa);
      await loadWorkspace();
      onTranscriptChanged?.();
      setNotice("Speech analytics and opening hook diagnostics refreshed from latest transcript.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to recompute speech analytics.");
    } finally {
      setBusyAction(false);
    }
  }

  async function handleCopyTranscript() {
    if (!transcript) return;
    const text = transcript.segments.map((s) => s.edited_text).join(" ");
    await navigator.clipboard.writeText(text);
    setCopiedNotice(true);
    window.setTimeout(() => setCopiedNotice(false), 2000);
  }

  async function handleDownloadExport(fmt: "txt" | "srt" | "vtt") {
    try {
      const content = await api.fetchTranscriptExport(edit.id, fmt, false);
      const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `transcript-${edit.id.slice(0, 8)}.${fmt}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : `Failed to export ${fmt.toUpperCase()}.`);
    }
  }

  if (!edit.file_sha256) {
    return (
      <Card id="transcript-workspace" className="space-y-2">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-100">
            Transcript &amp; Speech Analytics (whisper.cpp Local)
          </h2>
          <Badge tone="neutral">Media Required</Badge>
        </div>
        <p className="text-xs text-slate-400">
          Import or attach a local `.mp4` or `.mov` video first to enable offline multilingual
          speech recognition and speech rate diagnostics.
        </p>
      </Card>
    );
  }

  return (
    <Card id="transcript-workspace" className="space-y-5" data-testid="transcript-workspace">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-base font-semibold text-slate-100">
              Transcript &amp; Speech Analytics (whisper.cpp Local)
            </h2>
            {transcript && (
              <>
                <Badge tone="accent">
                  {transcript.model_name} · {transcript.detected_language ?? transcript.language_mode}
                </Badge>
                <Badge tone={transcript.needs_human_review ? "warn" : "success"}>
                  {transcript.needs_human_review
                    ? `Needs Review · Rev #${transcript.current_revision}`
                    : `Reviewed · Rev #${transcript.current_revision}`}
                </Badge>
              </>
            )}
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Runs offline on Apple Silicon Metal GPU. Original ASR text is always preserved alongside
            your edits and revision snapshots.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {!isJobActive && (
            <Button
              size="sm"
              onClick={handleStartTranscription}
              disabled={busyAction}
              data-testid="generate-transcript-btn"
            >
              {transcript ? (
                <>
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Re-transcribe
                </>
              ) : (
                <>
                  <Languages className="h-3.5 w-3.5" aria-hidden="true" />
                  Generate Transcript
                </>
              )}
            </Button>
          )}
          {isJobActive && (
            <Button
              variant="danger"
              size="sm"
              onClick={handleCancelJob}
              disabled={busyAction || latestJob?.cancel_requested}
              data-testid="cancel-transcript-btn"
            >
              <Square className="h-3.5 w-3.5" aria-hidden="true" />
              {latestJob?.cancel_requested ? "Cancelling..." : "Cancel"}
            </Button>
          )}
          {(latestJob?.status === "failed_retryable" ||
            latestJob?.status === "failed_terminal" ||
            latestJob?.status === "cancelled") && (
            <Button
              variant="secondary"
              size="sm"
              onClick={handleRetryJob}
              disabled={busyAction}
              data-testid="retry-transcript-btn"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Retry Transcription
            </Button>
          )}
        </div>
      </div>

      {/* Model & language settings bar */}
      <div className="grid gap-3 rounded-lg border border-slate-800 bg-slate-950/70 p-3 md:grid-cols-3">
        <div>
          <label htmlFor="tx-lang-mode" className="block text-[11px] font-medium text-slate-300">
            Language Mode
          </label>
          <select
            id="tx-lang-mode"
            value={languageMode}
            onChange={(e) => setLanguageMode(e.target.value as WhisperLanguageMode)}
            className="mt-1 w-full rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
          >
            <option value="auto">Auto-detect (EN / HI / Mixed)</option>
            <option value="en">English (en)</option>
            <option value="hi">Hindi / Devanagari (hi)</option>
          </select>
          <p className="mt-1 text-[10px] text-slate-400">
            Whisper has no native Hinglish language flag; use Auto or EN/HI with glossary terms below.
          </p>
        </div>

        <div>
          <label htmlFor="tx-model-name" className="block text-[11px] font-medium text-slate-300">
            Local Whisper Model
          </label>
          <select
            id="tx-model-name"
            value={modelName}
            onChange={(e) => setModelName(e.target.value as WhisperModelName)}
            className="mt-1 w-full rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
          >
            <option value="small">small (465 MiB — Recommended EN/HI accuracy)</option>
            <option value="base">base (141 MiB — Faster English)</option>
            <option value="tiny">tiny (74 MiB — Lightweight draft)</option>
          </select>
        </div>

        <div>
          <label htmlFor="tx-domain-prompt" className="block text-[11px] font-medium text-slate-300">
            Optional Hinglish / Domain Glossary Prompt
          </label>
          <input
            id="tx-domain-prompt"
            type="text"
            value={domainPrompt}
            onChange={(e) => setDomainPrompt(e.target.value)}
            placeholder="e.g. PostgreSQL, FFmpeg, ContentIQ Lab"
            className="mt-1 w-full rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
          />
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-200"
        >
          <XCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {notice && (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{notice}</span>
        </div>
      )}

      {/* Active worker progress bar */}
      {isJobActive && latestJob && (
        <div
          className="space-y-2 rounded-lg border border-sky-500/30 bg-sky-500/10 p-3"
          data-testid="transcript-progress"
        >
          <div className="flex items-center justify-between text-xs text-sky-100">
            <span className="flex items-center gap-2 font-medium">
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              {latestJob.status === "queued"
                ? "Queued for single-concurrency local worker..."
                : `Stage: ${latestJob.progress_stage ?? "transcribing"}`}
            </span>
            <span className="font-mono">
              {latestJob.progress_pct != null ? `${latestJob.progress_pct}%` : "Working..."}
            </span>
          </div>
          {latestJob.progress_pct != null ? (
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
              <div
                className="h-full bg-sky-400 transition-all"
                style={{ width: `${Math.max(4, latestJob.progress_pct)}%` }}
              />
            </div>
          ) : (
            <div className="h-1.5 w-full animate-pulse rounded-full bg-sky-500/40" />
          )}
        </div>
      )}

      {latestJob &&
        (latestJob.status === "failed_terminal" ||
          latestJob.status === "failed_retryable" ||
          latestJob.status === "cancelled") &&
        !isJobActive && (
          <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-100">
            <p className="font-semibold">
              Latest transcription {latestJob.status}: {latestJob.error_code ?? "STOPPED"}
            </p>
            <p className="mt-0.5 text-amber-200/90">{latestJob.error_message}</p>
          </div>
        )}

      {loading && (
        <p className="text-xs text-slate-400">Loading transcript and speech analytics...</p>
      )}

      {!loading && !transcript && !isJobActive && (
        <div className="rounded-lg border border-dashed border-slate-800 p-6 text-center text-xs text-slate-400">
          No local transcript exists for this edit version yet. Choose a language mode and click{" "}
          <strong className="text-slate-200">Generate Transcript</strong> to run local whisper.cpp.
        </div>
      )}

      {transcript && (
        <div className="space-y-4">
          {dirtySegmentIds.size > 0 && (
            <div
              role="alert"
              className="flex items-center gap-2 rounded-lg border border-amber-500/50 bg-amber-500/15 px-3 py-2 text-xs text-amber-100"
              data-testid="unsaved-transcript-banner"
            >
              <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>
                You have {dirtySegmentIds.size} unsaved transcript edit(s). Save individual
                segments before leaving or reloading.
              </span>
            </div>
          )}

          {(transcript.speech_analytics_outdated || transcript.hooks_outdated) && (
            <div
              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-amber-100"
              data-testid="outdated-analytics-banner"
            >
              <span>
                Transcript edits were saved since speech analytics / hook diagnostics were last
                computed.
              </span>
              <Button
                size="sm"
                variant="secondary"
                onClick={handleReanalyseAll}
                disabled={busyAction}
                data-testid="reanalyse-corrected-btn"
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Reanalyse Corrected Content
              </Button>
            </div>
          )}

          {/* Action Toolbar */}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="relative min-w-[220px] flex-1 max-w-sm">
              <Search
                className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400"
                aria-hidden="true"
              />
              <input
                type="search"
                aria-label="Search transcript segments"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search edited or raw ASR text..."
                className="w-full rounded-md border border-slate-700 bg-slate-950 py-1.5 pl-8 pr-2.5 text-xs text-slate-100"
              />
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              <Button
                variant={showRawDiff ? "primary" : "secondary"}
                size="sm"
                onClick={() => setShowRawDiff((v) => !v)}
              >
                <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                {showRawDiff ? "Hide Raw ASR Diff" : "Compare Raw ASR"}
              </Button>
              <Button
                variant={showRevisions ? "primary" : "secondary"}
                size="sm"
                onClick={() => setShowRevisions((v) => !v)}
                data-testid="toggle-revisions-btn"
              >
                <History className="h-3.5 w-3.5" aria-hidden="true" />
                Revisions ({revisions.length})
              </Button>
              {transcript.needs_human_review && (
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={handleMarkReviewed}
                  disabled={busyAction}
                  data-testid="mark-reviewed-btn"
                >
                  <Check className="h-3.5 w-3.5" aria-hidden="true" />
                  Mark Reviewed
                </Button>
              )}
              <Button
                variant="secondary"
                size="sm"
                onClick={handleCopyTranscript}
                data-testid="copy-transcript-btn"
              >
                <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                {copiedNotice ? "Copied!" : "Copy"}
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => handleDownloadExport("txt")}
                data-testid="export-txt-btn"
              >
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                TXT
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => handleDownloadExport("srt")}
                data-testid="export-srt-btn"
              >
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                SRT
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => handleDownloadExport("vtt")}
                data-testid="export-vtt-btn"
              >
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                WebVTT
              </Button>
            </div>
          </div>

          {/* Revision history panel */}
          {showRevisions && (
            <div
              className="space-y-2 rounded-lg border border-slate-800 bg-slate-950 p-3"
              data-testid="revisions-drawer"
            >
              <p className="text-xs font-semibold text-slate-200">
                Immutable Revision History (raw ASR preserved in Revision #1)
              </p>
              <div className="space-y-1.5">
                {revisions.map((rev) => (
                  <div
                    key={rev.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-slate-800 bg-slate-900 px-3 py-2 text-xs"
                  >
                    <div>
                      <span className="font-semibold text-slate-100">
                        Revision #{rev.revision_number}
                      </span>{" "}
                      <Badge tone="neutral">{rev.source}</Badge>
                      <span className="ml-2 text-slate-400">
                        {rev.word_count} words · {rev.note ?? "Snapshot"}
                      </span>
                    </div>
                    {rev.revision_number !== transcript.current_revision && (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => handleRestoreRevision(rev.revision_number)}
                        disabled={busyAction}
                      >
                        <RotateCcw className="h-3 w-3" aria-hidden="true" />
                        Restore
                      </Button>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Timestamped Segments */}
          {transcript.segments.length === 0 ? (
            <div className="rounded-lg border border-slate-800 bg-slate-950 p-4 text-xs text-slate-300">
              No spoken words were returned for this audio track (silent or non-speech audio).
            </div>
          ) : (
            <div className="max-h-[420px] space-y-2 overflow-y-auto pr-1">
              {visibleSegments.map((seg) => {
                const isActive =
                  currentMs >= seg.start_ms && currentMs <= seg.end_ms;
                const draftVal = drafts[seg.id] ?? seg.edited_text;
                const isDirty = draftVal.trim() !== seg.edited_text.trim();
                const wasEdited = seg.edited_text !== seg.raw_asr_text;
                return (
                  <div
                    key={seg.id}
                    data-testid={`transcript-segment-${seg.segment_index}`}
                    className={`rounded-lg border p-3 transition-colors ${
                      isActive
                        ? "border-sky-400 bg-sky-500/10"
                        : "border-slate-800 bg-slate-950/70"
                    }`}
                  >
                    <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          onClick={() => onSeekToSeconds(seg.start_ms / 1000)}
                          className="inline-flex items-center gap-1 rounded border border-sky-500/40 bg-sky-500/10 px-2 py-0.5 font-mono text-[11px] font-semibold text-sky-200 hover:bg-sky-500/20 cursor-pointer"
                          data-testid={`seek-segment-${seg.segment_index}`}
                        >
                          <PlayCircle className="h-3 w-3" aria-hidden="true" />
                          {formatTimestampMs(seg.start_ms)} – {formatTimestampMs(seg.end_ms)}
                        </button>
                        <Badge tone="neutral">{seg.detected_script}</Badge>
                        {seg.is_human_verified && <Badge tone="success">Verified</Badge>}
                        {wasEdited && <Badge tone="accent">Edited</Badge>}
                      </div>

                      <div className="flex items-center gap-1.5">
                        {isDirty && (
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() =>
                              setDrafts((prev) => ({ ...prev, [seg.id]: seg.edited_text }))
                            }
                          >
                            Reset
                          </Button>
                        )}
                        <Button
                          size="sm"
                          variant={isDirty ? "primary" : "secondary"}
                          disabled={!isDirty || savingSegmentId === seg.id}
                          onClick={() => handleSaveSegment(seg.id)}
                          data-testid={`save-segment-${seg.segment_index}`}
                        >
                          <Save className="h-3 w-3" aria-hidden="true" />
                          {savingSegmentId === seg.id ? "Saving..." : "Save Edit"}
                        </Button>
                      </div>
                    </div>

                    <textarea
                      aria-label={`Transcript segment ${seg.segment_index + 1} text`}
                      rows={2}
                      value={draftVal}
                      onChange={(e) =>
                        setDrafts((prev) => ({ ...prev, [seg.id]: e.target.value }))
                      }
                      className="w-full rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-sm text-slate-100 focus:border-sky-400 focus:outline-none"
                    />

                    {(showRawDiff || wasEdited) && (
                      <p className="mt-1.5 text-[11px] text-slate-400">
                        <span className="font-semibold text-slate-300">Raw ASR:</span>{" "}
                        {seg.raw_asr_text}
                      </p>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          {/* Reproducible Speech Analytics Sub-panel */}
          {speech && (
            <div
              className="space-y-3 rounded-lg border border-slate-800 bg-slate-950/90 p-4"
              data-testid="speech-analytics-panel"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <h3 className="text-sm font-semibold text-slate-100">
                    Speech Pace, Fillers &amp; Pause Analytics
                  </h3>
                  <Badge tone={speech.is_outdated ? "warn" : "neutral"}>
                    {speech.is_outdated
                      ? `Outdated (computed on Rev #${speech.transcript_revision})`
                      : `Rev #${speech.transcript_revision}`}
                  </Badge>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => setShowFormulas((v) => !v)}
                  >
                    {showFormulas ? "Hide Formulas" : "Formulas & Limits"}
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={handleReanalyseAll}
                    disabled={busyAction}
                  >
                    <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                    Recompute
                  </Button>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-md border border-slate-800 bg-slate-900 p-2.5">
                  <p className="text-[11px] text-slate-400">Word Count</p>
                  <p className="mt-0.5 text-lg font-bold text-slate-100">
                    {speech.metrics.word_count.value ?? 0}
                  </p>
                </div>
                <div className="rounded-md border border-slate-800 bg-slate-900 p-2.5">
                  <p className="text-[11px] text-slate-400">Overall Speaking Rate</p>
                  <p className="mt-0.5 text-lg font-bold text-slate-100">
                    {speech.metrics.overall_wpm.value != null
                      ? `${speech.metrics.overall_wpm.value} WPM`
                      : "Unavailable"}
                  </p>
                </div>
                <div className="rounded-md border border-slate-800 bg-slate-900 p-2.5">
                  <p className="text-[11px] text-slate-400">Active Speech Rate</p>
                  <p className="mt-0.5 text-lg font-bold text-slate-100">
                    {speech.metrics.active_wpm.value != null
                      ? `${speech.metrics.active_wpm.value} WPM`
                      : "Unavailable"}
                  </p>
                </div>
                <div className="rounded-md border border-slate-800 bg-slate-900 p-2.5">
                  <p className="text-[11px] text-slate-400">First Speech Onset</p>
                  {speech.metrics.first_speech.timestamp_ms != null ? (
                    <button
                      type="button"
                      onClick={() =>
                        onSeekToSeconds((speech.metrics.first_speech.timestamp_ms ?? 0) / 1000)
                      }
                      className="mt-0.5 font-mono text-lg font-bold text-sky-300 hover:underline cursor-pointer"
                    >
                      {formatTimestampMs(speech.metrics.first_speech.timestamp_ms)}
                    </button>
                  ) : (
                    <p className="mt-0.5 text-sm text-slate-400">Unavailable</p>
                  )}
                </div>
              </div>

              <div className="grid gap-3 md:grid-cols-3 text-xs">
                <div className="rounded-md border border-slate-800 bg-slate-900/70 p-3">
                  <p className="font-semibold text-slate-200">
                    Fillers ({speech.metrics.filler_summary.value ?? 0})
                  </p>
                  {(speech.metrics.filler_summary.items?.length ?? 0) === 0 ? (
                    <p className="mt-1 text-slate-400">None of the configured filler tokens matched.</p>
                  ) : (
                    <ul className="mt-1 space-y-1 text-slate-300">
                      {speech.metrics.filler_summary.items!.slice(0, 6).map((item, idx) => (
                        <li key={idx}>
                          <code>{String(item.term)}</code> × {String(item.count)}{" "}
                          <span className="text-[10px] text-slate-400">
                            ({item.needs_context_review ? "review context" : "hesitation"})
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <div className="rounded-md border border-slate-800 bg-slate-900/70 p-3">
                  <p className="font-semibold text-slate-200">
                    Repetitions ({speech.metrics.repetition_summary.value ?? 0})
                  </p>
                  {(speech.metrics.repetition_summary.items?.length ?? 0) === 0 ? (
                    <p className="mt-1 text-slate-400">No immediate word or phrase repeats detected.</p>
                  ) : (
                    <ul className="mt-1 space-y-1 text-slate-300">
                      {speech.metrics.repetition_summary.items!.slice(0, 5).map((item, idx) => (
                        <li key={idx}>
                          &ldquo;{String(item.phrase)}&rdquo;{" "}
                          <span className="text-[10px] text-slate-400">
                            ({item.likely_meaningful_emphasis ? "keep if emphasis" : "duplicate"})
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <div className="rounded-md border border-slate-800 bg-slate-900/70 p-3">
                  <p className="font-semibold text-slate-200">Non-Overlapping Pauses</p>
                  <p className="mt-1 text-slate-300">
                    Merged pause total:{" "}
                    <strong>
                      {((speech.metrics.pause_summary.merged_non_overlapping_pause_ms ?? 0) / 1000).toFixed(2)}s
                    </strong>{" "}
                    ({speech.metrics.pause_summary.pause_count ?? 0} interval(s))
                  </p>
                  <p className="mt-1 text-[11px] text-slate-400">
                    Longest pause:{" "}
                    {((speech.metrics.pause_summary.longest_pause_ms ?? 0) / 1000).toFixed(2)}s
                  </p>
                </div>
              </div>

              {showFormulas && (
                <div className="space-y-1.5 rounded-md border border-slate-800 bg-slate-900 p-3 text-[11px] text-slate-300">
                  {Object.values(speech.metrics).map((m) => (
                    <p key={m.label}>
                      <strong className="text-slate-100">{m.label}:</strong> {m.formula} —{" "}
                      <span className="text-slate-400">{m.limitations}</span>
                    </p>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </Card>
  );
}
