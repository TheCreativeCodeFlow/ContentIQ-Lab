"use client";

import React, { useMemo, useRef, useState } from "react";
import type { ObservationType, TechnicalObservation } from "@/lib/api";
import { formatTimestampMs } from "@/lib/utils";

export type TimelineCategory = "all" | "silence" | "black" | "scene" | "audio";

export function observationCategory(obsType: ObservationType): Exclude<TimelineCategory, "all"> {
  if (obsType === "pause") return "silence";
  if (obsType === "black_frame") return "black";
  if (obsType === "scene_cut") return "scene";
  return "audio";
}

export const OBS_META: Record<
  Exclude<TimelineCategory, "all">,
  { label: string; symbol: string; pillClass: string; trackClass: string }
> = {
  silence: {
    label: "Silence / Pauses",
    symbol: "⏸",
    pillClass: "border-amber-400/50 bg-amber-400/15 text-amber-200",
    trackClass: "bg-amber-400/80 border-amber-200",
  },
  black: {
    label: "Black Frames",
    symbol: "■",
    pillClass: "border-violet-400/50 bg-violet-400/15 text-violet-200",
    trackClass: "bg-violet-400/80 border-violet-200",
  },
  scene: {
    label: "Scene Cuts",
    symbol: "◆",
    pillClass: "border-sky-400/50 bg-sky-400/15 text-sky-200",
    trackClass: "bg-sky-400 border-sky-100",
  },
  audio: {
    label: "Audio & Loudness",
    symbol: "♪",
    pillClass: "border-emerald-400/50 bg-emerald-400/15 text-emerald-200",
    trackClass: "bg-emerald-400/80 border-emerald-200",
  },
};

export function InteractiveTimeline({
  durationMs,
  currentTimeSec,
  observations,
  categoryFilter,
  onCategoryChange,
  onSeekToSeconds,
}: {
  durationMs: number;
  currentTimeSec: number;
  observations: TechnicalObservation[];
  categoryFilter: TimelineCategory;
  onCategoryChange: (cat: TimelineCategory) => void;
  onSeekToSeconds: (sec: number) => void;
}) {
  const trackRef = useRef<HTMLDivElement | null>(null);
  const markerRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const [hoveredObs, setHoveredObs] = useState<TechnicalObservation | null>(null);

  const safeDurationMs = Math.max(1, durationMs);
  const playheadPct = Math.max(
    0,
    Math.min(100, ((currentTimeSec * 1000) / safeDurationMs) * 100),
  );

  // Exclude whole-file loudness_integrated band from timeline overlay clutter unless filtered to audio,
  // or keep timestamped events + whole-file markers distinguishable.
  const timelineItems = useMemo(() => {
    return observations.filter((obs) => {
      if (categoryFilter === "all") {
        // Keep full-duration loudness_integrated in the summary card & observation list so it doesn't cover 100% of timeline track.
        if (obs.obs_type === "loudness_integrated") return false;
        return true;
      }
      if (categoryFilter !== observationCategory(obs.obs_type)) return false;
      return true;
    });
  }, [observations, categoryFilter]);

  function handleTrackClick(ev: React.MouseEvent<HTMLDivElement>) {
    if ((ev.target as HTMLElement).closest("button")) return;
    const rect = trackRef.current?.getBoundingClientRect();
    if (!rect || rect.width <= 0) return;
    const ratio = Math.max(0, Math.min(1, (ev.clientX - rect.left) / rect.width));
    onSeekToSeconds((ratio * safeDurationMs) / 1000);
  }

  function handleMarkerKeyDown(idx: number, ev: React.KeyboardEvent<HTMLButtonElement>) {
    if (ev.key === "ArrowRight") {
      ev.preventDefault();
      const next = markerRefs.current[Math.min(timelineItems.length - 1, idx + 1)];
      next?.focus();
    } else if (ev.key === "ArrowLeft") {
      ev.preventDefault();
      const prev = markerRefs.current[Math.max(0, idx - 1)];
      prev?.focus();
    }
  }

  return (
    <div className="space-y-3 rounded-xl border border-slate-800 bg-slate-950/70 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Filter observations by category">
          {(
            [
              ["all", "All Events", "◈"],
              ["silence", OBS_META.silence.label, OBS_META.silence.symbol],
              ["black", OBS_META.black.label, OBS_META.black.symbol],
              ["scene", OBS_META.scene.label, OBS_META.scene.symbol],
              ["audio", OBS_META.audio.label, OBS_META.audio.symbol],
            ] as const
          ).map(([key, label, symbol]) => {
            const active = categoryFilter === key;
            return (
              <button
                key={key}
                type="button"
                aria-pressed={active}
                data-testid={`timeline-filter-${key}`}
                onClick={() => onCategoryChange(key)}
                className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium cursor-pointer transition-colors ${
                  active
                    ? "border-sky-400 bg-sky-400/20 text-sky-100"
                    : "border-slate-700 bg-slate-900 text-slate-300 hover:bg-slate-800"
                }`}
              >
                <span aria-hidden="true">{symbol}</span>
                <span>{label}</span>
              </button>
            );
          })}
        </div>
        <span className="font-mono text-xs text-slate-400">
          {formatTimestampMs(Math.round(currentTimeSec * 1000))} / {formatTimestampMs(safeDurationMs)}
        </span>
      </div>

      {/* Synchronized Timeline Track */}
      <div
        ref={trackRef}
        role="region"
        aria-label="Synchronized observation timeline"
        onClick={handleTrackClick}
        data-testid="interactive-timeline-track"
        className="relative h-14 w-full cursor-pointer overflow-visible rounded-lg border border-slate-800 bg-slate-900/90"
      >
        {/* Tick grid */}
        {[25, 50, 75].map((pct) => (
          <div
            key={pct}
            aria-hidden="true"
            style={{ left: `${pct}%` }}
            className="pointer-events-none absolute top-0 bottom-0 w-px bg-slate-800"
          />
        ))}

        {/* Observation intervals & markers */}
        {timelineItems.map((obs, idx) => {
          const cat = observationCategory(obs.obs_type);
          const meta = OBS_META[cat];
          const leftPct = Math.max(0, Math.min(99, (obs.start_ms / safeDurationMs) * 100));
          const spanPct =
            obs.end_ms > obs.start_ms
              ? Math.max(1.2, Math.min(100 - leftPct, ((obs.end_ms - obs.start_ms) / safeDurationMs) * 100))
              : 1.4;
          const isPoint = obs.obs_type === "scene_cut" || obs.end_ms === obs.start_ms;
          const ariaText = `${obs.obs_type.replaceAll("_", " ")} at ${formatTimestampMs(obs.start_ms)}${
            obs.duration_ms ? ` (${(obs.duration_ms / 1000).toFixed(2)}s)` : ""
          } — seek to timestamp`;

          return (
            <button
              key={obs.id}
              ref={(el) => {
                markerRefs.current[idx] = el;
              }}
              type="button"
              aria-label={ariaText}
              data-testid={`timeline-marker-${obs.obs_type}-${idx}`}
              onMouseEnter={() => setHoveredObs(obs)}
              onMouseLeave={() => setHoveredObs((prev) => (prev?.id === obs.id ? null : prev))}
              onFocus={() => setHoveredObs(obs)}
              onBlur={() => setHoveredObs((prev) => (prev?.id === obs.id ? null : prev))}
              onKeyDown={(ev) => handleMarkerKeyDown(idx, ev)}
              onClick={(ev) => {
                ev.stopPropagation();
                onSeekToSeconds(obs.start_ms / 1000);
              }}
              style={{
                left: `${leftPct}%`,
                width: isPoint ? "14px" : `${spanPct}%`,
                transform: isPoint ? "translateX(-50%)" : undefined,
              }}
              className={`absolute top-2 bottom-2 flex items-center justify-center rounded border text-[10px] font-bold text-slate-950 shadow-sm transition-transform ${isPoint ? "z-10" : "z-0"} hover:z-20 hover:scale-y-110 focus:z-20 focus:outline-none focus-visible:ring-2 focus-visible:ring-white cursor-pointer ${meta.trackClass}`}
            >
              <span aria-hidden="true" className="truncate px-0.5">
                {meta.symbol}
              </span>
            </button>
          );
        })}

        {/* Current Playhead */}
        <div
          aria-hidden="true"
          data-testid="timeline-playhead"
          style={{ left: `${playheadPct}%` }}
          className="pointer-events-none absolute -top-1 -bottom-1 z-30 w-0.5 bg-rose-400 shadow-[0_0_8px_rgba(251,113,133,0.8)]"
        />
      </div>

      {/* Tooltip / Accessibility readout */}
      <div
        role="status"
        aria-live="polite"
        data-testid="timeline-tooltip"
        className="min-h-[38px] rounded-lg border border-slate-800/80 bg-slate-900/60 px-3 py-2 text-xs text-slate-300"
      >
        {hoveredObs ? (
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-semibold text-slate-100">
              {OBS_META[observationCategory(hoveredObs.obs_type)].symbol}{" "}
              {hoveredObs.obs_type.replaceAll("_", " ")} • {formatTimestampMs(hoveredObs.start_ms)}
              {hoveredObs.end_ms > hoveredObs.start_ms
                ? ` – ${formatTimestampMs(hoveredObs.end_ms)}`
                : ""}
            </span>
            <span className="text-slate-300">{hoveredObs.explanation}</span>
          </div>
        ) : (
          <span className="text-slate-400">
            Hover, focus, or click any timeline marker (or track position) to seek the player.
            Showing {timelineItems.length} timeline marker(s).
          </span>
        )}
      </div>
    </div>
  );
}
