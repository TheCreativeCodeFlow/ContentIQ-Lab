"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Copy,
  PlayCircle,
  RefreshCw,
  Sparkles,
  XCircle,
} from "lucide-react";
import {
  api,
  ApiError,
  type EditVersion,
  type HookAnalysisResponse,
} from "@/lib/api";
import { formatTimestampMs } from "@/lib/utils";
import { Badge, Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export function HookDiagnosticsPanel({
  edit,
  refreshToken,
  onSeekToSeconds,
}: {
  edit: EditVersion;
  refreshToken?: number;
  onSeekToSeconds: (sec: number) => void;
}) {
  const [analysis, setAnalysis] = useState<HookAnalysisResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedWindow, setSelectedWindow] = useState<"3s" | "5s" | "10s">("3s");
  const [templateDrafts, setTemplateDrafts] = useState<Record<number, string>>({});
  const [copiedRank, setCopiedRank] = useState<number | null>(null);

  const loadHook = useCallback(async () => {
    try {
      const data = await api.getHookAnalysis(edit.id);
      setAnalysis(data);
      const nextDrafts: Record<number, string> = {};
      for (const s of data.suggestions) {
        nextDrafts[s.rank_order] = s.suggested_hook_text;
      }
      setTemplateDrafts(nextDrafts);
      setError(null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setAnalysis(null);
        setError(null);
      } else {
        setError(err instanceof ApiError ? err.message : "Failed to load hook diagnostics.");
      }
    } finally {
      setLoading(false);
    }
  }, [edit.id]);

  useEffect(() => {
    setLoading(true);
    void loadHook();
  }, [loadHook, refreshToken, edit.file_sha256]);

  async function handleAnalyzeHook() {
    setBusy(true);
    setError(null);
    try {
      const data = await api.analyzeHooks(edit.id);
      setAnalysis(data);
      const nextDrafts: Record<number, string> = {};
      for (const s of data.suggestions) {
        nextDrafts[s.rank_order] = s.suggested_hook_text;
      }
      setTemplateDrafts(nextDrafts);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to run hook diagnostics.");
    } finally {
      setBusy(false);
    }
  }

  async function handleCopyTemplate(rankOrder: number) {
    const val = templateDrafts[rankOrder] ?? "";
    await navigator.clipboard.writeText(val);
    setCopiedRank(rankOrder);
    window.setTimeout(() => setCopiedRank(null), 1800);
  }

  const activeWin = analysis?.categories_json?.windows?.[selectedWindow] ?? null;

  return (
    <Card id="hook-diagnostics" className="space-y-4" data-testid="hook-diagnostics-panel">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-base font-semibold text-slate-100">
              Opening Hook Diagnostics (3s / 5s / 10s Deterministic Rules)
            </h2>
            {analysis && (
              <>
                <Badge tone={analysis.hook_label === "unclassified" ? "neutral" : "accent"}>
                  Primary: {analysis.hook_label}
                </Badge>
                {analysis.is_outdated && (
                  <Badge tone="warn">Outdated — transcript edited</Badge>
                )}
              </>
            )}
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Rule-based opening audit using transcript timestamps and M1 FFmpeg measurements. Never
            fabricates viral probability or predicted retention percentages.
          </p>
        </div>

        <Button
          size="sm"
          onClick={handleAnalyzeHook}
          disabled={busy}
          data-testid="analyze-hooks-btn"
        >
          {analysis ? (
            <>
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Reanalyse Opening
            </>
          ) : (
            <>
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              Analyze Opening Hook
            </>
          )}
        </Button>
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

      {loading && <p className="text-xs text-slate-400">Loading opening hook diagnostics...</p>}

      {!loading && !analysis && (
        <div className="rounded-lg border border-dashed border-slate-800 p-6 text-center text-xs text-slate-400">
          No opening hook audit has been run yet. Click{" "}
          <strong className="text-slate-200">Analyze Opening Hook</strong> after generating a
          transcript (or run now to inspect initial silence and opening cuts).
        </div>
      )}

      {analysis && (
        <div className="space-y-4">
          {analysis.has_timing_uncertainty && (
            <div
              role="status"
              className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-amber-100"
              data-testid="hook-timing-uncertainty-alert"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>
                Timing uncertainty: opening segment spans past the 3.00s boundary without word-level
                timestamps. Play 0:00–0:03 directly to confirm the exact word cut-off.
              </span>
            </div>
          )}

          {/* Opening measurements summary */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
            <div className="rounded-md border border-slate-800 bg-slate-950 p-3">
              <p className="text-slate-400">Matched Categories (0–3s)</p>
              <div className="mt-1 flex flex-wrap gap-1">
                {analysis.categories.map((cat) => (
                  <Badge key={cat} tone={cat === "unclassified" ? "neutral" : "accent"}>
                    {cat}
                  </Badge>
                ))}
              </div>
            </div>
            <div className="rounded-md border border-slate-800 bg-slate-950 p-3">
              <p className="text-slate-400">Initial Silence</p>
              <p className="mt-1 text-base font-bold text-slate-100">
                {analysis.initial_silence_ms != null
                  ? `${(analysis.initial_silence_ms / 1000).toFixed(2)}s`
                  : "0.00s / Unknown"}
              </p>
            </div>
            <div className="rounded-md border border-slate-800 bg-slate-950 p-3">
              <p className="text-slate-400">Scene Cuts (0–3s / 0–10s)</p>
              <p className="mt-1 text-base font-bold text-slate-100">
                {analysis.opening_cuts_count} /{" "}
                {analysis.categories_json.technical_inputs?.cuts_10s ?? analysis.opening_cuts_count}
              </p>
            </div>
            <div className="rounded-md border border-slate-800 bg-slate-950 p-3">
              <p className="text-slate-400">Opening Signals</p>
              <p className="mt-1 text-slate-200">
                Greeting prefix:{" "}
                <strong>
                  {analysis.categories_json.has_greeting_prefix
                    ? `Yes (${analysis.categories_json.greeting_phrase})`
                    : "No"}
                </strong>
                <br />
                Numerical cue:{" "}
                <strong>{analysis.categories_json.has_numerical_opening ? "Yes" : "No"}</strong>
              </p>
            </div>
          </div>

          {/* 3s / 5s / 10s Window Inspector */}
          <div className="space-y-2 rounded-lg border border-slate-800 bg-slate-950 p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold text-slate-200">Opening Window Evidence</span>
              <div className="flex gap-1" role="tablist" aria-label="Opening time windows">
                {(["3s", "5s", "10s"] as const).map((win) => (
                  <button
                    key={win}
                    type="button"
                    role="tab"
                    aria-selected={selectedWindow === win}
                    onClick={() => setSelectedWindow(win)}
                    className={`rounded px-2.5 py-1 text-xs font-semibold cursor-pointer ${
                      selectedWindow === win
                        ? "bg-sky-500/20 text-sky-200 border border-sky-400/50"
                        : "bg-slate-900 text-slate-400 border border-slate-800 hover:text-slate-200"
                    }`}
                  >
                    First {win}
                  </button>
                ))}
              </div>
            </div>

            {activeWin && (
              <div className="space-y-1.5 text-xs">
                <p className="rounded bg-slate-900 p-2.5 text-slate-100">
                  {activeWin.text || "(No spoken words recorded within this window)"}
                </p>
                {activeWin.timing_uncertainty_note && (
                  <p className="text-amber-300">{activeWin.timing_uncertainty_note}</p>
                )}
                <p className="text-[11px] text-slate-400">{analysis.rationale}</p>
              </div>
            )}
          </div>

          {/* Grounded Suggestions + Editable Templates */}
          <div className="space-y-2.5">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
              Evidence-Linked Observations &amp; Editable Templates
            </h3>
            {analysis.suggestions.map((sug) => {
              const ev = sug.evidence_refs;
              const ts = ev.timestamp_ms ?? 0;
              return (
                <div
                  key={sug.rank_order}
                  data-testid={`hook-suggestion-${sug.rank_order}`}
                  className="space-y-2 rounded-lg border border-slate-800 bg-slate-950/80 p-3 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Badge tone="neutral">{ev.rule_used ?? "heuristic"}</Badge>
                      <button
                        type="button"
                        onClick={() => onSeekToSeconds(ts / 1000)}
                        className="inline-flex items-center gap-1 font-mono text-sky-300 hover:underline cursor-pointer"
                      >
                        <PlayCircle className="h-3.5 w-3.5" aria-hidden="true" />
                        {formatTimestampMs(ts)}
                      </button>
                    </div>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => handleCopyTemplate(sug.rank_order)}
                    >
                      <Copy className="h-3 w-3" aria-hidden="true" />
                      {copiedRank === sug.rank_order ? "Copied!" : "Copy Template"}
                    </Button>
                  </div>

                  <p className="font-medium text-slate-100">{ev.observed_behaviour}</p>
                  <p className="text-slate-300">{sug.mechanism_reason}</p>
                  {ev.supporting_text && (
                    <p className="rounded border border-slate-800 bg-slate-900 px-2.5 py-1.5 text-[11px] text-slate-300">
                      <strong className="text-slate-200">Transcript quote:</strong> &ldquo;
                      {ev.supporting_text}&rdquo;
                    </p>
                  )}

                  <div>
                    <label
                      htmlFor={`hook-tpl-${sug.rank_order}`}
                      className="block text-[11px] font-medium text-slate-400"
                    >
                      Editable Opening Hook Template (uses your transcript facts only)
                    </label>
                    <input
                      id={`hook-tpl-${sug.rank_order}`}
                      type="text"
                      value={templateDrafts[sug.rank_order] ?? sug.suggested_hook_text}
                      onChange={(e) =>
                        setTemplateDrafts((prev) => ({
                          ...prev,
                          [sug.rank_order]: e.target.value,
                        }))
                      }
                      className="mt-1 w-full rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100"
                    />
                  </div>

                  {ev.evidence_limitation && (
                    <p className="text-[11px] text-slate-400">
                      <strong>Limitation:</strong> {ev.evidence_limitation}
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </Card>
  );
}
