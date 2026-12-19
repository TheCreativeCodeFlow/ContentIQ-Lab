"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Check,
  Clock,
  FlaskConical,
  Lock,
  Play,
  RefreshCw,
  X,
} from "lucide-react";
import {
  api,
  ApiError,
  type CohortMetricKey,
  type Experiment,
  type PlatformType,
  type Publication,
  type Recommendation,
} from "@/lib/api";
import { Badge, Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export default function ExperimentsLabPage() {
  const [workspace, setWorkspace] = useState<"personal" | "demo">("personal");
  const [recs, setRecs] = useState<Recommendation[]>([]);
  const [experiments, setExperiments] = useState<Experiment[]>([]);
  const [publications, setPublications] = useState<Publication[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Manual cold-start or rec-backed experiment form
  const [linkedRecId, setLinkedRecId] = useState<string>("");
  const [title, setTitle] = useState<string>("");
  const [hypothesis, setHypothesis] = useState<string>("");
  const [intendedChange, setIntendedChange] = useState<string>("");
  const [primaryMetric, setPrimaryMetric] = useState<CohortMetricKey>("follower_conversion_rate_pct");
  const [platform, setPlatform] = useState<PlatformType>("youtube_shorts");
  const [obsHours, setObsHours] = useState<number>(24);
  const [minEvidence, setMinEvidence] = useState<number>(2);
  const [threshold, setThreshold] = useState<number>(0.25);
  const [baselineVal, setBaselineVal] = useState<string>("");

  // Per-experiment actuals / adherence drafts
  const [actualDrafts, setActualDrafts] = useState<
    Record<string, { actual: string; deviations: string; implemented: boolean; pubIds: string[] }>
  >({});

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [recRes, expRes, pubRes] = await Promise.all([
        api.listRecommendations(workspace, undefined, 50, 0),
        api.listExperiments(workspace, undefined, 50, 0),
        api.listPublications({ workspace, status: "active", limit: 200 }),
      ]);
      setRecs(recRes.items);
      setExperiments(expRes.items);
      setPublications(pubRes);
      const nextDrafts: Record<
        string,
        { actual: string; deviations: string; implemented: boolean; pubIds: string[] }
      > = {};
      for (const ex of expRes.items) {
        nextDrafts[ex.id] = {
          actual: ex.actual_changes_made ?? "",
          deviations: ex.deviations_note ?? "",
          implemented: ex.suggestion_implemented ?? true,
          pubIds: ex.linked_publication_ids ?? [],
        };
      }
      setActualDrafts(nextDrafts);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load recommendations & experiments.");
    } finally {
      setLoading(false);
    }
  }, [workspace]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleDecision = async (
    recId: string,
    status: "accepted" | "modified" | "rejected" | "deferred",
  ) => {
    setError(null);
    setNotice(null);
    try {
      const updated = await api.recordRecommendationDecision(recId, {
        decision_status: status,
        decision_notes: `Creator recorded '${status}' in Experiment Lab.`,
      });
      setRecs((prev) => prev.map((r) => (r.id === recId ? updated : r)));
      if (status === "accepted" || status === "modified") {
        setLinkedRecId(updated.id);
        setTitle(`Experiment: ${updated.title}`);
        setHypothesis(`Applying '${updated.title}' will improve ${updated.target_metric}.`);
        setIntendedChange(updated.recommended_action);
        setPrimaryMetric(updated.target_metric);
      }
      setNotice(`Recorded decision '${status}' on recommendation.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to record decision.");
    }
  };

  const handleCreateExperiment = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      const exp = await api.createExperiment({
        workspace,
        recommendation_id: linkedRecId || null,
        title,
        hypothesis_statement: hypothesis,
        intended_change: intendedChange,
        primary_metric: primaryMetric,
        platform,
        observation_window_hours: obsHours,
        min_evidence_count: minEvidence,
        practical_effect_threshold: threshold,
        baseline_value: baselineVal.trim() !== "" ? Number(baselineVal) : null,
        launch_immediately: false,
      });
      setNotice(`Created experiment "${exp.title}" (Plan v${exp.plan_version}, Draft).`);
      setTitle("");
      setHypothesis("");
      setIntendedChange("");
      setLinkedRecId("");
      setBaselineVal("");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create experiment.");
    }
  };

  const handleLaunch = async (expId: string) => {
    setError(null);
    try {
      await api.launchExperiment(expId);
      setNotice("Experiment launched and original hypothesis/plan locked cleanly.");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to launch experiment.");
    }
  };

  const handleSaveActualsAndEvaluate = async (expId: string) => {
    const draft = actualDrafts[expId];
    setError(null);
    try {
      if (draft) {
        await api.updateExperiment(expId, {
          actual_changes_made: draft.actual || null,
          deviations_note: draft.deviations || null,
          suggestion_implemented: draft.implemented,
          linked_publication_ids: draft.pubIds,
        });
      }
      const outcome = await api.evaluateExperiment(expId, {});
      setNotice(
        `Evaluated Outcome v${outcome.evaluation_version}: ${outcome.verdict.toUpperCase()} (${outcome.observed_direction}).`,
      );
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Evaluation failed.");
    }
  };

  const handleCancel = async (expId: string) => {
    setError(null);
    try {
      await api.cancelExperiment(expId);
      setNotice("Experiment cancelled cleanly; locked plan history preserved.");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to cancel experiment.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <FlaskConical className="h-5 w-5 text-sky-400" aria-hidden="true" />
            <h1 className="text-2xl font-bold tracking-tight text-slate-50">
              Recommendations &amp; Experiment Lab
            </h1>
          </div>
          <p className="mt-1 text-sm text-slate-300">
            Review evidence-backed recommendations, lock pre-test experiment hypotheses, track real
            adherence, and evaluate outcomes cleanly without causal inflation.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <label htmlFor="exp-workspace" className="text-xs font-medium text-slate-300">
            Workspace
          </label>
          <select
            id="exp-workspace"
            value={workspace}
            onChange={(e) => setWorkspace(e.target.value as "personal" | "demo")}
            className="min-h-[40px] rounded-lg border border-slate-700 bg-slate-900 px-3 text-sm text-slate-100"
          >
            <option value="personal">Personal Workspace</option>
            <option value="demo">Synthetic Demo</option>
          </select>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-500/40 bg-rose-950/40 px-4 py-3 text-sm text-rose-200"
        >
          {error}
        </div>
      )}
      {notice && (
        <div
          role="status"
          className="rounded-lg border border-emerald-500/40 bg-emerald-950/40 px-4 py-3 text-sm text-emerald-200"
        >
          {notice}
        </div>
      )}

      {/* Recommendations Decision Queue */}
      <Card className="space-y-3">
        <h2 className="text-base font-semibold text-slate-100">
          Rule-Based Recommendation Queue ({recs.length})
        </h2>
        {recs.length === 0 ? (
          <p className="text-sm text-slate-400">
            No recommendations generated yet. Generate one from Cohort Comparator or create a manual
            cold-start hypothesis below.
          </p>
        ) : (
          <div className="space-y-3">
            {recs.map((rec) => (
              <div
                key={rec.id}
                className="rounded-lg border border-slate-800 bg-slate-950/70 p-4 space-y-2"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Badge
                      tone={
                        rec.decision_status === "accepted" || rec.decision_status === "modified"
                          ? "success"
                          : rec.decision_status === "rejected"
                            ? "warn"
                            : "neutral"
                      }
                    >
                      {rec.decision_status}
                    </Badge>
                    <h3 className="text-sm font-semibold text-slate-100">{rec.title}</h3>
                  </div>
                  {rec.estimated_effort_minutes !== null && (
                    <span className="inline-flex items-center gap-1 text-xs text-slate-400">
                      <Clock className="h-3.5 w-3.5" /> ~{rec.estimated_effort_minutes} min effort
                    </span>
                  )}
                </div>
                <p className="text-xs text-slate-300">{rec.observation}</p>
                <p className="text-xs text-sky-200">Action: {rec.recommended_action}</p>
                <p className="text-[11px] text-amber-200">{rec.uncertainty_note}</p>
                <div className="flex flex-wrap gap-2 pt-1">
                  <Button
                    type="button"
                    size="sm"
                    onClick={() => handleDecision(rec.id, "accepted")}
                  >
                    <Check className="mr-1 h-3.5 w-3.5" /> Accept
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    onClick={() => handleDecision(rec.id, "modified")}
                  >
                    Modify
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    onClick={() => handleDecision(rec.id, "deferred")}
                  >
                    Defer
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    onClick={() => handleDecision(rec.id, "rejected")}
                  >
                    <X className="mr-1 h-3.5 w-3.5" /> Reject
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Manual Cold-Start or Rec-Backed Experiment Creation */}
      <Card className="space-y-4">
        <div>
          <h2 className="text-base font-semibold text-slate-100">
            Create Controlled Experiment (Works With or Without History)
          </h2>
          <p className="text-xs text-slate-400">
            Cold-start creators can test manual hypotheses directly without a prior recommendation
            or saved comparison.
          </p>
        </div>

        <form onSubmit={handleCreateExperiment} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <label htmlFor="exp-title" className="block text-xs font-medium text-slate-300">
                Experiment Title
              </label>
              <input
                id="exp-title"
                required
                minLength={3}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Direct Outcome Opening vs Greeting"
                className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
              />
            </div>

            <div>
              <label htmlFor="exp-platform" className="block text-xs font-medium text-slate-300">
                Platform
              </label>
              <select
                id="exp-platform"
                value={platform}
                onChange={(e) => setPlatform(e.target.value as PlatformType)}
                className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
              >
                <option value="youtube_shorts">YouTube Shorts</option>
                <option value="instagram_reels">Instagram Reels</option>
              </select>
            </div>

            <div>
              <label htmlFor="exp-metric" className="block text-xs font-medium text-slate-300">
                Primary Metric
              </label>
              <select
                id="exp-metric"
                value={primaryMetric}
                onChange={(e) => setPrimaryMetric(e.target.value as CohortMetricKey)}
                className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
              >
                <option value="follower_conversion_rate_pct">Follower Conversion Rate (%)</option>
                <option value="engagement_rate_by_views_pct">Engagement Rate by Views (%)</option>
                <option value="avg_percentage_watched">Average % Watched (%)</option>
                <option value="share_rate_pct">Share Rate (%)</option>
                <option value="followers_per_production_hour">Followers / Hour (/hr)</option>
              </select>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="exp-hyp" className="block text-xs font-medium text-slate-300">
                Locked Hypothesis Statement
              </label>
              <input
                id="exp-hyp"
                required
                minLength={5}
                value={hypothesis}
                onChange={(e) => setHypothesis(e.target.value)}
                placeholder="State measurable pre-specified outcome expectation..."
                className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
              />
            </div>

            <div>
              <label htmlFor="exp-change" className="block text-xs font-medium text-slate-300">
                Intended Single Edit Change
              </label>
              <input
                id="exp-change"
                required
                minLength={3}
                value={intendedChange}
                onChange={(e) => setIntendedChange(e.target.value)}
                placeholder="e.g. Cut 0-1s greeting; lead with result frame"
                className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
              />
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-4">
            <div>
              <label htmlFor="exp-age" className="block text-xs font-medium text-slate-300">
                Observation Age (h)
              </label>
              <input
                id="exp-age"
                type="number"
                value={obsHours}
                onChange={(e) => setObsHours(Number(e.target.value))}
                className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="exp-minn" className="block text-xs font-medium text-slate-300">
                Min Evidence Posts
              </label>
              <input
                id="exp-minn"
                type="number"
                min={1}
                value={minEvidence}
                onChange={(e) => setMinEvidence(Number(e.target.value))}
                className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="exp-thresh" className="block text-xs font-medium text-slate-300">
                Effect Threshold
              </label>
              <input
                id="exp-thresh"
                type="number"
                step="0.05"
                min={0}
                value={threshold}
                onChange={(e) => setThreshold(Number(e.target.value))}
                className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="exp-base" className="block text-xs font-medium text-slate-300">
                Manual Baseline (opt)
              </label>
              <input
                id="exp-base"
                type="number"
                step="0.01"
                value={baselineVal}
                onChange={(e) => setBaselineVal(e.target.value)}
                placeholder="auto or numeric"
                className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
              />
            </div>
          </div>

          <div className="flex justify-end">
            <Button type="submit" disabled={loading}>
              Create Draft Experiment
            </Button>
          </div>
        </form>
      </Card>

      {/* Experiments List */}
      <div className="space-y-4">
        <h2 className="text-base font-semibold text-slate-100">
          Experiments ({experiments.length})
        </h2>
        {experiments.map((exp) => {
          const draft = actualDrafts[exp.id] ?? {
            actual: exp.actual_changes_made ?? "",
            deviations: exp.deviations_note ?? "",
            implemented: exp.suggestion_implemented ?? true,
            pubIds: exp.linked_publication_ids ?? [],
          };
          const latest = exp.latest_outcome;

          return (
            <Card key={exp.id} className="space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <Badge tone={exp.status === "evaluated" ? "success" : "accent"}>
                      {exp.status}
                    </Badge>
                    {exp.locked_plan && (
                      <Badge tone="neutral">
                        <Lock className="mr-1 inline h-3 w-3" /> Plan v{exp.plan_version} Locked
                      </Badge>
                    )}
                    <h3 className="text-base font-semibold text-slate-50">{exp.title}</h3>
                  </div>
                  <p className="mt-1 text-xs text-slate-300">
                    <strong>Hypothesis:</strong> {exp.hypothesis_statement}
                  </p>
                  <p className="text-xs text-slate-400">
                    <strong>Intended change:</strong> {exp.intended_change} • Age{" "}
                    {exp.observation_window_hours}h ± {exp.tolerance_hours}h • Min N=
                    {exp.min_evidence_count}
                  </p>
                </div>

                <div className="flex gap-2">
                  {exp.status === "draft" && (
                    <Button type="button" size="sm" onClick={() => handleLaunch(exp.id)}>
                      <Play className="mr-1 h-3.5 w-3.5" /> Launch &amp; Lock Plan
                    </Button>
                  )}
                  {exp.status !== "cancelled" && (
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      onClick={() => handleCancel(exp.id)}
                    >
                      Cancel
                    </Button>
                  )}
                </div>
              </div>

              {exp.status !== "cancelled" && (
                <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 space-y-3">
                  <p className="text-xs font-semibold text-slate-200">
                    Execution Tracking &amp; Adherence (Separate from Acceptance)
                  </p>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label
                        htmlFor={`actual-${exp.id}`}
                        className="block text-[11px] text-slate-400"
                      >
                        Actual Changes Made
                      </label>
                      <input
                        id={`actual-${exp.id}`}
                        value={draft.actual}
                        onChange={(e) =>
                          setActualDrafts((prev) => ({
                            ...prev,
                            [exp.id]: { ...draft, actual: e.target.value },
                          }))
                        }
                        className="mt-1 min-h-[36px] w-full rounded border border-slate-700 bg-slate-900 px-2.5 text-xs text-slate-100"
                      />
                    </div>
                    <div>
                      <label
                        htmlFor={`dev-${exp.id}`}
                        className="block text-[11px] text-slate-400"
                      >
                        Deviations / Confounder Notes
                      </label>
                      <input
                        id={`dev-${exp.id}`}
                        value={draft.deviations}
                        onChange={(e) =>
                          setActualDrafts((prev) => ({
                            ...prev,
                            [exp.id]: { ...draft, deviations: e.target.value },
                          }))
                        }
                        className="mt-1 min-h-[36px] w-full rounded border border-slate-700 bg-slate-900 px-2.5 text-xs text-slate-100"
                      />
                    </div>
                  </div>

                  <div className="space-y-1">
                    <p className="text-[11px] text-slate-400">Link Revised Publications:</p>
                    <div className="flex flex-wrap gap-2">
                      {publications.map((p) => (
                        <label
                          key={p.id}
                          className="flex items-center gap-1 rounded border border-slate-800 bg-slate-900 px-2 py-1 text-[11px] text-slate-200"
                        >
                          <input
                            type="checkbox"
                            checked={draft.pubIds.includes(p.id)}
                            onChange={(e) => {
                              const next = e.target.checked
                                ? [...draft.pubIds, p.id]
                                : draft.pubIds.filter((x) => x !== p.id);
                              setActualDrafts((prev) => ({
                                ...prev,
                                [exp.id]: { ...draft, pubIds: next },
                              }));
                            }}
                          />
                          {p.project_title} ({p.platform})
                        </label>
                      ))}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <label className="flex items-center gap-2 text-xs text-slate-200">
                      <input
                        type="checkbox"
                        checked={draft.implemented}
                        onChange={(e) =>
                          setActualDrafts((prev) => ({
                            ...prev,
                            [exp.id]: { ...draft, implemented: e.target.checked },
                          }))
                        }
                      />
                      Suggestion was genuinely implemented (Adherence Verified)
                    </label>
                    <Button
                      type="button"
                      size="sm"
                      onClick={() => handleSaveActualsAndEvaluate(exp.id)}
                    >
                      <RefreshCw className="mr-1.5 h-3.5 w-3.5" /> Save &amp; Evaluate
                    </Button>
                  </div>
                </div>
              )}

              {latest && (
                <div className="rounded-lg border border-slate-800 bg-slate-900/50 p-3 space-y-1.5 text-xs">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge
                      tone={
                        latest.verdict === "supported"
                          ? "success"
                          : latest.verdict === "refuted"
                            ? "warn"
                            : "neutral"
                      }
                    >
                      Outcome v{latest.evaluation_version}: {latest.verdict.toUpperCase()}
                    </Badge>
                    <span className="text-slate-300">
                      Direction: <strong>{latest.observed_direction}</strong> • Strength:{" "}
                      <strong>{latest.evidence_strength}</strong> • Delta:{" "}
                      <strong>
                        {latest.absolute_delta !== null ? latest.absolute_delta : "Unavailable"}
                      </strong>
                    </span>
                    {latest.is_stale && (
                      <Badge tone="warn">
                        <AlertTriangle className="mr-1 inline h-3 w-3" /> STALE (Re-evaluate)
                      </Badge>
                    )}
                  </div>
                  <p className="text-slate-300">{latest.uncertainty_note}</p>
                  {latest.is_stale && latest.stale_reason && (
                    <p className="text-amber-200">Staleness reason: {latest.stale_reason}</p>
                  )}
                  {latest.confounders_detected.length > 0 && (
                    <p className="text-amber-200">
                      Confounders:{" "}
                      {latest.confounders_detected.map((c) => `${c.code} (${c.detail})`).join("; ")}
                    </p>
                  )}
                </div>
              )}
            </Card>
          );
        })}
      </div>
    </div>
  );
}
