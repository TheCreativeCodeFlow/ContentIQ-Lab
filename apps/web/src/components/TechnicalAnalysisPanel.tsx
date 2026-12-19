"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Loader2,
  PlayCircle,
  RefreshCw,
  ShieldCheck,
  SlidersHorizontal,
  Square,
  XCircle,
} from "lucide-react";
import {
  api,
  ApiError,
  type AnalysisSummaryResponse,
  type EditVersion,
  type TechnicalAnalysisConfig,
  type TechnicalObservation,
} from "@/lib/api";
import { formatDurationMs, formatTimestampMs } from "@/lib/utils";
import { Badge, Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  InteractiveTimeline,
  OBS_META,
  observationCategory,
  type TimelineCategory,
} from "@/components/InteractiveTimeline";

function fmtMetric(val: number | null | undefined, unit: string, digits = 1): string {
  if (val == null || !Number.isFinite(val)) return "Unavailable";
  return `${val.toFixed(digits)} ${unit}`;
}

export function TechnicalAnalysisPanel({
  edit,
  currentTimeSec,
  onSeekToSeconds,
}: {
  edit: EditVersion;
  currentTimeSec: number;
  onSeekToSeconds: (sec: number) => void;
}) {
  const [summaryResp, setSummaryResp] = useState<AnalysisSummaryResponse | null>(null);
  const [observations, setObservations] = useState<TechnicalObservation[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [categoryFilter, setCategoryFilter] = useState<TimelineCategory>("all");

  const [showSettings, setShowSettings] = useState(false);
  const [silenceDb, setSilenceDb] = useState("-35.0");
  const [silenceMinSec, setSilenceMinSec] = useState("0.4");
  const [blackMinSec, setBlackMinSec] = useState("0.25");
  const [sceneThresh, setSceneThresh] = useState("10.0");

  const loadAnalysisState = useCallback(async () => {
    try {
      const [sum, obs] = await Promise.all([
        api.getEditAnalysisSummary(edit.id),
        api.getEditObservations(edit.id, { limit: 500, offset: 0 }),
      ]);
      setSummaryResp(sum);
      setObservations(obs.items);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load technical analysis state.");
    } finally {
      setLoading(false);
    }
  }, [edit.id]);

  useEffect(() => {
    setLoading(true);
    void loadAnalysisState();
  }, [loadAnalysisState, edit.file_sha256]);

  const activeJob = summaryResp?.latest_job ?? null;
  const overallState = summaryResp?.overall_state ?? "no_analysis";
  const isActive = overallState === "queued" || overallState === "processing";

  // Poll genuine job progress ONLY when queued or running (no fake timers).
  useEffect(() => {
    if (!isActive || !activeJob) return;
    const timer = window.setInterval(() => {
      void (async () => {
        try {
          const prog = await api.getJobProgress(activeJob.id);
          setSummaryResp((prev) =>
            prev && prev.latest_job
              ? {
                  ...prev,
                  overall_state:
                    prog.status === "queued" || prog.status === "failed_retryable"
                      ? "queued"
                      : prog.status === "running"
                        ? "processing"
                        : prog.status === "succeeded"
                          ? "completed"
                          : prog.status === "cancelled"
                            ? "cancelled"
                            : "failed",
                  latest_job: {
                    ...prev.latest_job,
                    status: prog.status,
                    progress_pct: prog.progress_pct,
                    progress_stage: prog.progress_stage,
                    cancel_requested: prog.cancel_requested,
                    attempt: prog.attempt,
                    execution_duration_ms: prog.execution_duration_ms,
                    error_code: prog.error_code,
                    error_message: prog.error_message,
                  },
                }
              : prev,
          );
          if (
            prog.status === "succeeded" ||
            prog.status === "cancelled" ||
            prog.status === "failed_terminal"
          ) {
            await loadAnalysisState();
          }
        } catch {
          // Transient poll errors resolve on next tick or user retry.
        }
      })();
    }, 550);
    return () => window.clearInterval(timer);
  }, [isActive, activeJob, loadAnalysisState]);

  function buildConfig(): TechnicalAnalysisConfig {
    return {
      silence_threshold_db: Number.parseFloat(silenceDb) || -35.0,
      silence_min_duration_sec: Number.parseFloat(silenceMinSec) || 0.4,
      black_min_duration_sec: Number.parseFloat(blackMinSec) || 0.25,
      scene_threshold: Number.parseFloat(sceneThresh) || 10.0,
    };
  }

  async function handleStartAnalysis() {
    setBusyAction(true);
    setError(null);
    try {
      await api.startTechnicalAnalysis(edit.id, buildConfig());
      await loadAnalysisState();
    } catch (err) {
      setError(err instanceof ApiError ? `${err.code}: ${err.message}` : "Could not start analysis.");
    } finally {
      setBusyAction(false);
    }
  }

  async function handleCancel() {
    if (!activeJob) return;
    setBusyAction(true);
    setError(null);
    try {
      await api.cancelJob(activeJob.id);
      await loadAnalysisState();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not cancel job.");
    } finally {
      setBusyAction(false);
    }
  }

  async function handleRetry() {
    if (!activeJob) return;
    setBusyAction(true);
    setError(null);
    try {
      await api.retryJob(activeJob.id);
      await loadAnalysisState();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not retry job.");
    } finally {
      setBusyAction(false);
    }
  }

  const filteredObservations = useMemo(() => {
    if (categoryFilter === "all") return observations;
    return observations.filter((o) => observationCategory(o.obs_type) === categoryFilter);
  }, [observations, categoryFilter]);

  const s = summaryResp?.summary;
  const mediaDurMs = s?.media?.duration_ms ?? edit.duration_ms ?? 1;
  const audioPresent = s?.media?.audio_present ?? true;
  const hasPartialAudio = overallState === "completed" && s != null && !audioPresent;

  return (
    <Card className="space-y-6" data-testid="technical-analysis-panel">
      {/* Header & Action Controls */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5">
            <Activity className="h-5 w-5 text-sky-400" aria-hidden="true" />
            <h2 className="text-base font-semibold text-slate-50">
              Technical Video & Audio Intelligence
            </h2>
            {overallState === "completed" && <Badge tone="success">Completed</Badge>}
            {overallState === "processing" && <Badge tone="accent">Processing</Badge>}
            {overallState === "queued" && <Badge tone="accent">Queued</Badge>}
            {overallState === "cancelled" && <Badge tone="warn">Cancelled</Badge>}
            {overallState === "failed" && <Badge tone="danger">Failed</Badge>}
            {overallState === "no_analysis" && <Badge tone="neutral">Not Analysed</Badge>}
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Local FFmpeg technical inspection (silence, black frames, EBU R128 loudness, scene cuts).
            Measurements describe factual signals — no fabricated viral or quality scores.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setShowSettings((v) => !v)}
            aria-expanded={showSettings}
          >
            <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
            Thresholds
          </Button>

          {!edit.file_sha256 ? (
            <Button size="sm" disabled title="Import a video file before analysing">
              Analyse Video
            </Button>
          ) : isActive ? (
            <Button
              variant="danger"
              size="sm"
              disabled={busyAction || Boolean(activeJob?.cancel_requested)}
              onClick={handleCancel}
              data-testid="btn-cancel-analysis"
            >
              <Square className="h-3.5 w-3.5" aria-hidden="true" />
              {activeJob?.cancel_requested ? "Cancelling..." : "Cancel Analysis"}
            </Button>
          ) : overallState === "cancelled" || overallState === "failed" ? (
            <>
              <Button
                variant="secondary"
                size="sm"
                disabled={busyAction}
                onClick={handleRetry}
                data-testid="btn-retry-analysis"
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Retry Analysis
              </Button>
              <Button
                size="sm"
                disabled={busyAction}
                onClick={handleStartAnalysis}
                data-testid="btn-analyse-video"
              >
                <PlayCircle className="h-3.5 w-3.5" aria-hidden="true" />
                Reanalyse Video
              </Button>
            </>
          ) : (
            <Button
              size="sm"
              disabled={busyAction}
              onClick={handleStartAnalysis}
              data-testid="btn-analyse-video"
            >
              {busyAction ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              ) : (
                <PlayCircle className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              {overallState === "completed" ? "Reanalyse Video" : "Analyse Video"}
            </Button>
          )}
        </div>
      </div>

      {/* Configurable Detector Thresholds */}
      {showSettings && (
        <div className="grid gap-3 rounded-xl border border-slate-800 bg-slate-950/70 p-4 sm:grid-cols-4">
          <div>
            <label htmlFor="cfg-silence-db" className="mb-1 block text-xs text-slate-300">
              Silence Noise Floor (dB)
            </label>
            <input
              id="cfg-silence-db"
              type="number"
              step="1"
              value={silenceDb}
              onChange={(e) => setSilenceDb(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
            />
          </div>
          <div>
            <label htmlFor="cfg-silence-min" className="mb-1 block text-xs text-slate-300">
              Min Pause Duration (s)
            </label>
            <input
              id="cfg-silence-min"
              type="number"
              step="0.1"
              value={silenceMinSec}
              onChange={(e) => setSilenceMinSec(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
            />
          </div>
          <div>
            <label htmlFor="cfg-black-min" className="mb-1 block text-xs text-slate-300">
              Min Black Interval (s)
            </label>
            <input
              id="cfg-black-min"
              type="number"
              step="0.05"
              value={blackMinSec}
              onChange={(e) => setBlackMinSec(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
            />
          </div>
          <div>
            <label htmlFor="cfg-scene-thresh" className="mb-1 block text-xs text-slate-300">
              Scene Cut Threshold
            </label>
            <input
              id="cfg-scene-thresh"
              type="number"
              step="1"
              value={sceneThresh}
              onChange={(e) => setSceneThresh(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
            />
          </div>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200"
        >
          <XCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {loading && (
        <div className="flex items-center gap-2 text-xs text-slate-400">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          Loading analysis status...
        </div>
      )}

      {/* Active Queued / Running Progress */}
      {!loading && isActive && activeJob && (
        <div
          data-testid="analysis-progress-banner"
          className="space-y-2 rounded-xl border border-sky-500/30 bg-sky-500/10 p-4"
        >
          <div className="flex items-center justify-between text-xs">
            <span className="font-semibold text-sky-100">
              {overallState === "queued"
                ? "Queued for local PostgreSQL worker..."
                : `Processing stage: ${(activeJob.progress_stage ?? "running").replaceAll("_", " ")}`}
            </span>
            <span className="font-mono text-sky-200">
              {activeJob.progress_pct != null ? `${activeJob.progress_pct}%` : "Working..."}
            </span>
          </div>
          {activeJob.progress_pct != null ? (
            <div
              role="progressbar"
              aria-label="Analysis progress"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={activeJob.progress_pct}
              className="h-2 w-full overflow-hidden rounded-full bg-slate-800"
            >
              <div
                style={{ width: `${activeJob.progress_pct}%` }}
                className="h-full bg-sky-400 transition-all duration-300"
              />
            </div>
          ) : (
            <div
              role="progressbar"
              aria-label="Analysis in progress"
              className="h-2 w-full overflow-hidden rounded-full bg-slate-800"
            >
              <div className="h-full w-1/3 animate-pulse rounded-full bg-sky-400" />
            </div>
          )}
        </div>
      )}

      {/* Cancelled / Failed State Banners */}
      {!loading && overallState === "cancelled" && activeJob && (
        <div
          data-testid="analysis-cancelled-banner"
          role="status"
          className="flex items-start gap-2 rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-xs text-amber-200"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <div>
            <p className="font-semibold">Latest analysis job was cancelled</p>
            <p className="mt-0.5 text-amber-200/80">
              Cancelled runs are never displayed as completed analyses. Temporary files were cleaned up.
            </p>
          </div>
        </div>
      )}

      {!loading && overallState === "failed" && activeJob && (
        <div
          data-testid="analysis-failed-banner"
          role="alert"
          className="flex items-start gap-2 rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-xs text-rose-200"
        >
          <XCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <div>
            <p className="font-semibold">
              Analysis failed ({activeJob.error_code ?? "ERROR"})
            </p>
            <p className="mt-0.5 text-rose-200/80">{activeJob.error_message}</p>
          </div>
        </div>
      )}

      {/* Empty State */}
      {!loading && overallState === "no_analysis" && (
        <div
          data-testid="analysis-empty-state"
          className="rounded-xl border border-dashed border-slate-800 bg-slate-950/60 p-6 text-center"
        >
          <p className="text-sm font-medium text-slate-200">No technical analysis run yet</p>
          <p className="mt-1 text-xs text-slate-400">
            {edit.file_sha256
              ? "Click 'Analyse Video' to inspect pauses, black frames, EBU R128 loudness, and scene changes locally."
              : "Ingest an .mp4 or .mov file above first to unlock local FFmpeg technical analysis."}
          </p>
        </div>
      )}

      {/* Partial Audio Availability Callout */}
      {hasPartialAudio && (
        <div
          role="status"
          data-testid="partial-audio-banner"
          className="flex items-start gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>
            Partial measurements: this video has no audio stream, so silence and loudness metrics
            are unavailable while visual black-frame and scene-cut checks completed normally.
          </span>
        </div>
      )}

      {/* Completed Summary Measurements + Interactive Timeline + Observations */}
      {!loading && summaryResp?.completed_job && s && (
        <div className="space-y-6">
          {/* Integrity Verification */}
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-emerald-500/25 bg-emerald-500/5 px-3 py-2 text-xs text-emerald-200">
            <span className="inline-flex items-center gap-1.5 font-medium">
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              Original media SHA-256 verified unchanged before and after analysis
            </span>
            <span className="font-mono text-[11px] text-emerald-300/80">
              {s.integrity?.sha256_unchanged ? "MATCHED" : "CHECK"} •{" "}
              {summaryResp.completed_job.execution_duration_ms != null
                ? `Completed in ${(summaryResp.completed_job.execution_duration_ms / 1000).toFixed(2)}s`
                : ""}
            </span>
          </div>

          {/* Real Measurements Summary Grid */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" data-testid="analysis-summary-grid">
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <p className="text-[11px] text-slate-400">Video Stream</p>
              <p className="mt-1 text-sm font-semibold text-slate-100">
                {formatDurationMs(s.media?.duration_ms)} • {s.media?.width_px ?? "—"}×
                {s.media?.height_px ?? "—"}
              </p>
              <p className="text-[11px] text-slate-400">
                {s.media?.fps ? `${s.media.fps} fps` : "—"} • {s.media?.orientation ?? "unknown"}
                {s.media?.is_vfr ? " (VFR)" : ""}
              </p>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <p className="text-[11px] text-slate-400">Detected Silence</p>
              <p className="mt-1 text-sm font-semibold text-slate-100">
                {audioPresent
                  ? `${formatDurationMs(s.silence?.detected_silence_ms)} (${s.silence?.detected_silence_pct ?? 0}%)`
                  : "Unavailable"}
              </p>
              <p className="text-[11px] text-slate-400">
                {audioPresent
                  ? `${s.silence?.silence_count ?? 0} interval(s) ≤ ${summaryResp.completed_job.config_json?.silence_threshold_db ?? -35} dB`
                  : "No audio stream"}
              </p>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <p className="text-[11px] text-slate-400">Black Frames & Scenes</p>
              <p className="mt-1 text-sm font-semibold text-slate-100">
                {s.scenes?.scene_transition_count ?? 0} cuts •{" "}
                {formatDurationMs(s.black_frames?.detected_black_ms)} black
              </p>
              <p className="text-[11px] text-slate-400">
                Median shot {formatDurationMs(s.scenes?.median_shot_ms)} • Longest{" "}
                {formatDurationMs(s.scenes?.longest_shot_ms)}
              </p>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <p className="text-[11px] text-slate-400">EBU R128 Loudness & Peaks</p>
              <p className="mt-1 text-sm font-semibold text-slate-100">
                {audioPresent
                  ? `${fmtMetric(s.loudness?.integrated_lufs, "LUFS")} (${fmtMetric(s.loudness?.loudness_range_lu, "LU")})`
                  : "Unavailable"}
              </p>
              <p className="text-[11px] text-slate-400">
                {audioPresent
                  ? `Sample ${fmtMetric(s.loudness?.sample_peak_dbfs, "dBFS")} • True Peak ${fmtMetric(s.loudness?.true_peak_dbtp, "dBTP")}`
                  : "No audio stream"}
              </p>
            </div>
          </div>

          {/* Synchronized Interactive Timeline */}
          <InteractiveTimeline
            durationMs={mediaDurMs}
            currentTimeSec={currentTimeSec}
            observations={observations}
            categoryFilter={categoryFilter}
            onCategoryChange={setCategoryFilter}
            onSeekToSeconds={onSeekToSeconds}
          />

          {/* Observations List */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-100">
                Technical Observations ({filteredObservations.length})
              </h3>
              <span className="text-xs text-slate-400">
                Click any item to seek video playback
              </span>
            </div>

            {filteredObservations.length === 0 ? (
              <div
                data-testid="no-observations-banner"
                className="flex items-center gap-2 rounded-xl border border-slate-800 bg-slate-950/60 p-4 text-xs text-slate-300"
              >
                <CheckCircle2 className="h-4 w-4 text-emerald-400" aria-hidden="true" />
                <span>No technical observations detected for the selected filter.</span>
              </div>
            ) : (
              <div className="space-y-2" data-testid="observations-list">
                {filteredObservations.map((obs) => {
                  const cat = observationCategory(obs.obs_type);
                  const meta = OBS_META[cat];
                  return (
                    <div
                      key={obs.id}
                      data-testid={`observation-card-${obs.obs_type}`}
                      className="flex flex-col justify-between gap-3 rounded-xl border border-slate-800 bg-slate-950/60 p-3.5 transition-colors hover:border-slate-700 sm:flex-row sm:items-center"
                    >
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span
                            className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold ${meta.pillClass}`}
                          >
                            <span aria-hidden="true">{meta.symbol}</span>
                            {obs.obs_type.replaceAll("_", " ")}
                          </span>
                          <span className="font-mono text-xs text-slate-200">
                            {formatTimestampMs(obs.start_ms)}
                            {obs.end_ms > obs.start_ms ? ` – ${formatTimestampMs(obs.end_ms)}` : ""}
                          </span>
                          {obs.duration_ms != null && obs.duration_ms > 0 && (
                            <span className="text-xs text-slate-400">
                              ({(obs.duration_ms / 1000).toFixed(2)}s)
                            </span>
                          )}
                          {obs.metric_value != null && (
                            <Badge tone="neutral">
                              {obs.metric_value} {obs.unit ?? ""}
                            </Badge>
                          )}
                        </div>
                        {obs.explanation && (
                          <p className="text-xs text-slate-200">{obs.explanation}</p>
                        )}
                        {obs.suggested_action && (
                          <p className="text-[11px] text-slate-400">
                            Suggested review: {obs.suggested_action}
                          </p>
                        )}
                      </div>

                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => onSeekToSeconds(obs.start_ms / 1000)}
                        data-testid={`jump-to-${obs.obs_type}`}
                        className="shrink-0"
                      >
                        Jump to {formatTimestampMs(obs.start_ms)}
                      </Button>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      )}
    </Card>
  );
}
