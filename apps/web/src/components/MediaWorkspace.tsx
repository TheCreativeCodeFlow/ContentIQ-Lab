"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Film,
  FileVideo,
  Pause,
  Play,
  RotateCcw,
  RotateCw,
  Upload,
  Volume2,
  VolumeX,
} from "lucide-react";
import { api, ApiError, type EditVersion } from "@/lib/api";
import { formatBytes, formatDurationMs, formatTimestampMs } from "@/lib/utils";
import { Badge, Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export function MediaWorkspace({
  edit,
  onMediaUpdated,
  seekSignal,
  onTimeUpdateSeconds,
}: {
  edit: EditVersion;
  onMediaUpdated: (updated: EditVersion) => void;
  seekSignal?: { sec: number; token: number } | null;
  onTimeUpdateSeconds?: (sec: number) => void;
}) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [mode, setMode] = useState<"upload" | "local_path">("upload");
  const [localPath, setLocalPath] = useState("");
  const [storageMode, setStorageMode] = useState<"reference_readonly" | "managed_copy">("reference_readonly");
  const [allowDuplicate, setAllowDuplicate] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [currentTimeSec, setCurrentTimeSec] = useState(0);
  const [durationSec, setDurationSec] = useState(
    edit.duration_ms ? edit.duration_ms / 1000 : 0,
  );
  const [isPlaying, setIsPlaying] = useState(false);
  const [playbackRate, setPlaybackRate] = useState(1);
  const [volume, setVolume] = useState(1);
  const [muted, setMuted] = useState(false);
  const [previewUnsupported, setPreviewUnsupported] = useState(false);
  const [seekTarget, setSeekTarget] = useState("1.0");

  useEffect(() => {
    setPreviewUnsupported(false);
    setCurrentTimeSec(0);
    setIsPlaying(false);
    setDurationSec(edit.duration_ms ? edit.duration_ms / 1000 : 0);
  }, [edit.id, edit.file_sha256, edit.duration_ms]);

  useEffect(() => {
    if (!seekSignal) return;
    const el = videoRef.current;
    if (!el) return;
    const maxDur = Number.isFinite(el.duration) && el.duration > 0 ? el.duration : durationSec || seekSignal.sec;
    const bounded = Math.max(0, Math.min(seekSignal.sec, maxDur));
    el.currentTime = bounded;
    setCurrentTimeSec(bounded);
    onTimeUpdateSeconds?.(bounded);
  }, [seekSignal, durationSec, onTimeUpdateSeconds]);

  async function handleIngest(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      const res =
        mode === "upload"
          ? await (() => {
              if (!selectedFile) throw new Error("Choose an .mp4 or .mov file first.");
              return api.uploadMediaFile(edit.id, selectedFile, allowDuplicate);
            })()
          : await api.ingestMediaPath(edit.id, {
              local_path: localPath.trim(),
              media_storage_mode: storageMode,
              allow_duplicate: allowDuplicate,
            });

      onMediaUpdated(res.edit_version);
      setNotice(
        res.duplicate_detected
          ? `Video ingested (duplicate SHA-256 detected against ${res.matching_edit_ids.length} existing edit(s)).`
          : `Video ingested successfully (${res.edit_version.media_storage_mode}). Original file preserved.`,
      );
      setSelectedFile(null);
      setLocalPath("");
    } catch (err) {
      if (err instanceof ApiError) {
        setError(`${err.code}: ${err.message}`);
      } else if (err instanceof Error) {
        setError(err.message);
      } else {
        setError("Unexpected error during video ingestion.");
      }
    } finally {
      setBusy(false);
    }
  }

  function seekToSeconds(sec: number) {
    const el = videoRef.current;
    if (!el || Number.isNaN(sec)) return;
    const maxDur = Number.isFinite(el.duration) && el.duration > 0 ? el.duration : durationSec || sec;
    const bounded = Math.max(0, Math.min(sec, maxDur));
    el.currentTime = bounded;
    setCurrentTimeSec(bounded);
    onTimeUpdateSeconds?.(bounded);
  }

  function togglePlayPause() {
    const v = videoRef.current;
    if (!v) return;
    if (v.paused) {
      void v.play().catch(() => {
        setIsPlaying(false);
      });
    } else {
      v.pause();
    }
  }

  function handlePlayerKeyDown(ev: React.KeyboardEvent<HTMLDivElement>) {
    const tag = (ev.target as HTMLElement)?.tagName;
    if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
    if (ev.key === " " || ev.key.toLowerCase() === "k") {
      ev.preventDefault();
      togglePlayPause();
    } else if (ev.key.toLowerCase() === "j" || ev.key === "ArrowLeft") {
      ev.preventDefault();
      seekToSeconds(currentTimeSec - 1);
    } else if (ev.key.toLowerCase() === "l" || ev.key === "ArrowRight") {
      ev.preventDefault();
      seekToSeconds(currentTimeSec + 1);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      <Card className="space-y-5 lg:col-span-6">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-slate-50">
              Video Import — Edit v{edit.version_number}
            </h2>
            <p className="text-xs text-slate-400">
              Supports .mp4 and .mov exports from DaVinci Resolve. Original files are never altered.
            </p>
          </div>
          {edit.file_sha256 ? (
            <Badge tone="success">Media Linked</Badge>
          ) : (
            <Badge tone="neutral">No Media Yet</Badge>
          )}
        </div>

        <div className="flex gap-2" role="group" aria-label="Ingestion method">
          <Button
            variant={mode === "upload" ? "primary" : "secondary"}
            size="sm"
            onClick={() => setMode("upload")}
          >
            <Upload className="h-3.5 w-3.5" aria-hidden="true" />
            Upload Video File
          </Button>
          <Button
            variant={mode === "local_path" ? "primary" : "secondary"}
            size="sm"
            onClick={() => setMode("local_path")}
          >
            <FileVideo className="h-3.5 w-3.5" aria-hidden="true" />
            Local Disk Path
          </Button>
        </div>

        <form onSubmit={handleIngest} className="space-y-4">
          {mode === "upload" ? (
            <div className="space-y-1.5">
              <label htmlFor={`media-file-${edit.id}`} className="block text-sm font-medium text-slate-200">
                Select .mp4 or .mov file
              </label>
              <input
                id={`media-file-${edit.id}`}
                type="file"
                accept=".mp4,.mov,video/mp4,video/quicktime"
                onChange={(ev) => setSelectedFile(ev.target.files?.[0] ?? null)}
                className="block w-full cursor-pointer rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200 file:mr-3 file:rounded-md file:border-0 file:bg-slate-800 file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-slate-100 hover:file:bg-slate-700"
              />
              <p className="text-xs text-slate-400">
                Files are inspected via ffprobe, hashed (SHA-256), and stored read-only locally.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              <div className="space-y-1.5">
                <label htmlFor={`media-path-${edit.id}`} className="block text-sm font-medium text-slate-200">
                  Absolute local file path (.mp4 or .mov)
                </label>
                <input
                  id={`media-path-${edit.id}`}
                  type="text"
                  value={localPath}
                  onChange={(ev) => setLocalPath(ev.target.value)}
                  placeholder="/Users/.../Movies/rag-demo-v1.mov"
                  required
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-slate-100 placeholder:text-slate-500"
                />
              </div>
              <fieldset className="space-y-2">
                <legend className="text-xs font-medium text-slate-300">Storage Mode</legend>
                <div className="flex flex-wrap gap-4 text-sm text-slate-200">
                  <label className="inline-flex cursor-pointer items-center gap-2">
                    <input
                      type="radio"
                      name={`storage-mode-${edit.id}`}
                      value="reference_readonly"
                      checked={storageMode === "reference_readonly"}
                      onChange={() => setStorageMode("reference_readonly")}
                    />
                    <span>Reference Read-Only (Zero Disk Copy)</span>
                  </label>
                  <label className="inline-flex cursor-pointer items-center gap-2">
                    <input
                      type="radio"
                      name={`storage-mode-${edit.id}`}
                      value="managed_copy"
                      checked={storageMode === "managed_copy"}
                      onChange={() => setStorageMode("managed_copy")}
                    />
                    <span>Managed Read-Only Copy</span>
                  </label>
                </div>
              </fieldset>
            </div>
          )}

          <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={allowDuplicate}
              onChange={(ev) => setAllowDuplicate(ev.target.checked)}
            />
            <span>Allow linking if identical SHA-256 already exists in another edit</span>
          </label>

          {error && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}

          {notice && (
            <div
              role="status"
              aria-live="polite"
              className="flex items-start gap-2 rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs text-emerald-200"
            >
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{notice}</span>
            </div>
          )}

          <Button type="submit" disabled={busy}>
            {busy ? "Inspecting Media..." : "Ingest & Inspect Metadata"}
          </Button>
        </form>

        {edit.file_sha256 && (
          <div className="border-t border-slate-800 pt-4">
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
              Verified Container & Stream Metadata
            </h3>
            <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-xs">
              <div>
                <dt className="text-slate-400">Filename</dt>
                <dd className="truncate font-mono text-slate-100">{edit.original_filename ?? "—"}</dd>
              </div>
              <div>
                <dt className="text-slate-400">Storage Mode</dt>
                <dd className="font-mono text-slate-100">{edit.media_storage_mode}</dd>
              </div>
              <div>
                <dt className="text-slate-400">Duration</dt>
                <dd className="text-slate-100">{formatDurationMs(edit.duration_ms)}</dd>
              </div>
              <div>
                <dt className="text-slate-400">Resolution & FPS</dt>
                <dd className="text-slate-100">
                  {edit.width_px && edit.height_px ? `${edit.width_px}×${edit.height_px}` : "—"}
                  {edit.fps ? ` @ ${edit.fps} fps` : ""}
                </dd>
              </div>
              <div>
                <dt className="text-slate-400">Codecs</dt>
                <dd className="font-mono text-slate-100">
                  {edit.video_codec ?? "—"} / {edit.audio_codec ?? "no audio"}
                </dd>
              </div>
              <div>
                <dt className="text-slate-400">Size / Format</dt>
                <dd className="text-slate-100">
                  {formatBytes(edit.file_size_bytes)} ({edit.media_format ?? "—"})
                </dd>
              </div>
              <div className="col-span-2">
                <dt className="text-slate-400">SHA-256 Digest</dt>
                <dd className="break-all font-mono text-[11px] text-sky-300" data-testid="media-sha256">
                  {edit.file_sha256}
                </dd>
              </div>
            </dl>
          </div>
        )}
      </Card>

      <Card className="flex flex-col justify-between space-y-4 lg:col-span-6">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-slate-50">Local Byte-Range Preview</h2>
            <p className="text-[11px] text-slate-400">
              Shortcuts (when player focused): Space/K play-pause, J/L or arrows ±1s
            </p>
          </div>
          <span className="font-mono text-xs text-slate-200" data-testid="video-current-time">
            {formatTimestampMs(Math.round(currentTimeSec * 1000))} /{" "}
            {formatTimestampMs(Math.round((durationSec || (edit.duration_ms ?? 0) / 1000) * 1000))}
            <span className="ml-1.5 text-slate-400">({currentTimeSec.toFixed(2)}s)</span>
          </span>
        </div>

        {edit.file_sha256 ? (
          <div
            tabIndex={0}
            role="region"
            aria-label="Video player keyboard surface"
            onKeyDown={handlePlayerKeyDown}
            className="space-y-3 rounded-xl focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
          >
            <div className="overflow-hidden rounded-xl border border-slate-800 bg-black">
              <video
                ref={videoRef}
                controls
                preload="metadata"
                src={api.mediaStreamUrl(edit.id)}
                onLoadedMetadata={(ev) => {
                  const d = ev.currentTarget.duration;
                  if (Number.isFinite(d) && d > 0) setDurationSec(d);
                  ev.currentTarget.playbackRate = playbackRate;
                  ev.currentTarget.volume = volume;
                  ev.currentTarget.muted = muted;
                }}
                onTimeUpdate={(ev) => {
                  const t = ev.currentTarget.currentTime;
                  setCurrentTimeSec(t);
                  onTimeUpdateSeconds?.(t);
                }}
                onPlay={() => setIsPlaying(true)}
                onPause={() => setIsPlaying(false)}
                onError={() => setPreviewUnsupported(true)}
                className="mx-auto max-h-[380px] w-full bg-black object-contain"
              >
                Your browser cannot play this video codec inline.
              </video>
            </div>

            {previewUnsupported && (
              <div
                role="status"
                data-testid="unsupported-preview-notice"
                className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-200"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <span>
                  Browser inline playback could not decode this codec. Server-side FFmpeg technical
                  analysis remains fully available below.
                </span>
              </div>
            )}

            <div className="flex flex-wrap items-center gap-2 border-t border-slate-800 pt-3">
              <Button
                variant="secondary"
                size="sm"
                aria-label="Play / Pause"
                onClick={togglePlayPause}
              >
                {isPlaying ? (
                  <Pause className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  <Play className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                {isPlaying ? "Pause" : "Play"}
              </Button>
              <Button variant="secondary" size="sm" onClick={() => seekToSeconds(currentTimeSec - 1)}>
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                -1.0s
              </Button>
              <Button variant="secondary" size="sm" onClick={() => seekToSeconds(currentTimeSec + 1)}>
                <RotateCw className="h-3.5 w-3.5" aria-hidden="true" />
                +1.0s
              </Button>

              <div className="flex items-center gap-1.5">
                <label htmlFor={`speed-select-${edit.id}`} className="text-xs text-slate-400">
                  Speed
                </label>
                <select
                  id={`speed-select-${edit.id}`}
                  aria-label="Playback speed"
                  value={playbackRate}
                  onChange={(ev) => {
                    const rate = Number.parseFloat(ev.target.value);
                    setPlaybackRate(rate);
                    if (videoRef.current) videoRef.current.playbackRate = rate;
                  }}
                  className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-slate-100"
                >
                  {[0.5, 0.75, 1, 1.25, 1.5, 2].map((r) => (
                    <option key={r} value={r}>
                      {r}x
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  aria-label={muted ? "Unmute audio" : "Mute audio"}
                  onClick={() => {
                    const next = !muted;
                    setMuted(next);
                    if (videoRef.current) videoRef.current.muted = next;
                  }}
                  className="inline-flex min-h-[30px] min-w-[30px] items-center justify-center rounded-md border border-slate-700 bg-slate-950 text-slate-200 hover:bg-slate-800"
                >
                  {muted || volume === 0 ? (
                    <VolumeX className="h-3.5 w-3.5" aria-hidden="true" />
                  ) : (
                    <Volume2 className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                </button>
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.05}
                  aria-label="Audio volume"
                  value={muted ? 0 : volume}
                  onChange={(ev) => {
                    const nextVol = Number.parseFloat(ev.target.value);
                    setVolume(nextVol);
                    setMuted(nextVol === 0);
                    if (videoRef.current) {
                      videoRef.current.volume = nextVol;
                      videoRef.current.muted = nextVol === 0;
                    }
                  }}
                  className="h-1.5 w-20 accent-sky-400"
                />
              </div>

              <div className="ml-auto flex items-center gap-2">
                <label htmlFor={`seek-input-${edit.id}`} className="text-xs text-slate-400">
                  Seek (s)
                </label>
                <input
                  id={`seek-input-${edit.id}`}
                  type="number"
                  step="0.1"
                  min="0"
                  value={seekTarget}
                  onChange={(ev) => setSeekTarget(ev.target.value)}
                  className="w-20 rounded-md border border-slate-700 bg-slate-950 px-2 py-1.5 text-xs text-slate-100"
                />
                <Button size="sm" onClick={() => seekToSeconds(Number.parseFloat(seekTarget))}>
                  Jump
                </Button>
              </div>
            </div>
          </div>
        ) : (
          <div className="flex flex-1 flex-col items-center justify-center rounded-xl border border-dashed border-slate-800 bg-slate-950/60 p-8 text-center">
            <Film className="mb-3 h-8 w-8 text-slate-500" aria-hidden="true" />
            <p className="text-sm font-medium text-slate-300">No video linked to Edit v{edit.version_number}</p>
            <p className="mt-1 max-w-xs text-xs text-slate-400">
              Upload an .mp4 or .mov export or register a local disk path to inspect metadata and seek frames.
            </p>
          </div>
        )}
      </Card>
    </div>
  );
}
