"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  GitCompareArrows,
  Info,
  Sparkles,
  XCircle,
} from "lucide-react";
import {
  api,
  ApiError,
  type CohortMetricKey,
  type ComparisonRun,
  type PlatformType,
  type Publication,
} from "@/lib/api";
import { Badge, Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

const METRIC_LABELS: Record<CohortMetricKey, string> = {
  follower_conversion_rate_pct: "Follower Conversion Rate (%)",
  engagement_rate_by_views_pct: "Engagement Rate by Views (%)",
  avg_percentage_watched: "Average % Watched (%)",
  share_rate_pct: "Share Rate (%)",
  followers_per_production_hour: "Followers / Production Hour (/hr)",
};

function fmtStat(val: number | null, unit: string): string {
  if (val === null || Number.isNaN(val)) return "Unavailable";
  if (unit === "%" || unit === "pp") return `${val.toFixed(2)}%`;
  if (unit === "followers/hr") return `${val.toFixed(2)} /hr`;
  return val.toFixed(2);
}

export default function CohortComparatorPage() {
  const router = useRouter();
  const [workspace, setWorkspace] = useState<"personal" | "demo">("personal");
  const [platform, setPlatform] = useState<PlatformType>("youtube_shorts");
  const [ageBucket, setAgeBucket] = useState<number>(24);
  const [toleranceHours, setToleranceHours] = useState<number>(12);
  const [comparisonMode, setComparisonMode] = useState<"focal_post" | "two_groups">("focal_post");
  const [primaryMetric, setPrimaryMetric] = useState<CohortMetricKey>("follower_conversion_rate_pct");
  const [title, setTitle] = useState<string>("");
  const [topicFilter, setTopicFilter] = useState<string>("");
  const [hookFilter, setHookFilter] = useState<string>("");
  const [dedupGroups, setDedupGroups] = useState<boolean>(true);

  const [publications, setPublications] = useState<Publication[]>([]);
  const [focalPubId, setFocalPubId] = useState<string>("");
  const [groupAIds, setGroupAIds] = useState<string[]>([]);
  const [groupBIds, setGroupBIds] = useState<string[]>([]);

  const [savedRuns, setSavedRuns] = useState<ComparisonRun[]>([]);
  const [activeRun, setActiveRun] = useState<ComparisonRun | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [generatingRec, setGeneratingRec] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [pubs, comps] = await Promise.all([
        api.listPublications({ workspace, platform, status: "active", limit: 200 }),
        api.listCohortComparisons(workspace, 20, 0),
      ]);
      setPublications(pubs);
      setSavedRuns(comps.items);
      if (pubs.length > 0 && !pubs.some((p) => p.id === focalPubId)) {
        setFocalPubId(pubs[0].id);
      } else if (pubs.length === 0) {
        setFocalPubId("");
      }
      if (comps.items.length > 0 && !activeRun) {
        setActiveRun(comps.items[0]);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load publications or saved cohorts.");
    } finally {
      setLoading(false);
    }
  }, [workspace, platform, focalPubId, activeRun]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const toggleGroupId = (list: string[], setList: (v: string[]) => void, id: string) => {
    setList(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  };

  const handleRunComparison = async (e: React.FormEvent) => {
    e.preventDefault();
    setRunning(true);
    setError(null);
    setNotice(null);
    try {
      const run = await api.runCohortComparison({
        workspace,
        title: title.trim() || null,
        comparison_mode: comparisonMode,
        focal_publication_id: comparisonMode === "focal_post" ? focalPubId || null : null,
        group_a_publication_ids: comparisonMode === "two_groups" ? groupAIds : [],
        group_b_publication_ids: comparisonMode === "two_groups" ? groupBIds : [],
        primary_metric: primaryMetric,
        platform,
        age_bucket_hours: ageBucket,
        tolerance_hours: toleranceHours,
        topic_tag: topicFilter.trim() || null,
        hook_label: hookFilter.trim() || null,
        deduplicate_content_groups: dedupGroups,
        save_run: true,
      });
      setActiveRun(run);
      setSavedRuns((prev) => [run, ...prev.filter((r) => r.id !== run.id)]);
      setNotice("Same-age cohort comparison computed and saved.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Cohort comparison failed.");
    } finally {
      setRunning(false);
    }
  };

  const handleGenerateRecommendation = async () => {
    if (!activeRun) return;
    setGeneratingRec(true);
    setError(null);
    try {
      const rec = await api.generateRecommendation({
        workspace,
        comparison_run_id: activeRun.id,
      });
      setNotice(`Generated rule recommendation: "${rec.title}". Redirecting to Experiments...`);
      router.push(`/experiments?workspace=${workspace}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not generate recommendation.");
    } finally {
      setGeneratingRec(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <GitCompareArrows className="h-5 w-5 text-sky-400" aria-hidden="true" />
            <h1 className="text-2xl font-bold tracking-tight text-slate-50">
              Same-Age Cohort Comparator
            </h1>
          </div>
          <p className="mt-1 text-sm text-slate-300">
            Compare posts strictly inside identical platform, metric regime, and observation age
            windows with full inclusion &amp; exclusion ledgers.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <label htmlFor="cmp-workspace" className="text-xs font-medium text-slate-300">
            Workspace
          </label>
          <select
            id="cmp-workspace"
            value={workspace}
            onChange={(e) => {
              setActiveRun(null);
              setWorkspace(e.target.value as "personal" | "demo");
            }}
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

      <Card className="space-y-4">
        <form onSubmit={handleRunComparison} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label htmlFor="cmp-title" className="block text-xs font-medium text-slate-300">
                Comparison Title (optional)
              </label>
              <input
                id="cmp-title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. 24h Hook Test vs Baseline"
                className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
              />
            </div>

            <div>
              <label htmlFor="cmp-platform" className="block text-xs font-medium text-slate-300">
                Platform
              </label>
              <select
                id="cmp-platform"
                value={platform}
                onChange={(e) => setPlatform(e.target.value as PlatformType)}
                className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
              >
                <option value="youtube_shorts">YouTube Shorts</option>
                <option value="instagram_reels">Instagram Reels</option>
              </select>
            </div>

            <div>
              <label htmlFor="cmp-age" className="block text-xs font-medium text-slate-300">
                Fixed Age Bucket
              </label>
              <select
                id="cmp-age"
                value={ageBucket}
                onChange={(e) => setAgeBucket(Number(e.target.value))}
                className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
              >
                {[6, 12, 24, 48, 72, 168, 336, 720].map((b) => (
                  <option key={b} value={b}>
                    {b} hours
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="cmp-metric" className="block text-xs font-medium text-slate-300">
                Primary KPI
              </label>
              <select
                id="cmp-metric"
                value={primaryMetric}
                onChange={(e) => setPrimaryMetric(e.target.value as CohortMetricKey)}
                className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
              >
                {Object.entries(METRIC_LABELS).map(([k, lbl]) => (
                  <option key={k} value={k}>
                    {lbl}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label htmlFor="cmp-mode" className="block text-xs font-medium text-slate-300">
                Comparison Mode
              </label>
              <select
                id="cmp-mode"
                value={comparisonMode}
                onChange={(e) => setComparisonMode(e.target.value as "focal_post" | "two_groups")}
                className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
              >
                <option value="focal_post">Focal Post vs Peer Cohort</option>
                <option value="two_groups">Two Custom Groups (A vs B)</option>
              </select>
            </div>

            {comparisonMode === "focal_post" ? (
              <div>
                <label htmlFor="cmp-focal" className="block text-xs font-medium text-slate-300">
                  Focal Publication
                </label>
                <select
                  id="cmp-focal"
                  value={focalPubId}
                  onChange={(e) => setFocalPubId(e.target.value)}
                  className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
                >
                  {publications.length === 0 && <option value="">No publications on platform</option>}
                  {publications.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.project_title} (v{p.edit_version_number} • {p.account_label})
                    </option>
                  ))}
                </select>
              </div>
            ) : (
              <div className="sm:col-span-2 grid gap-2 sm:grid-cols-2">
                <div className="rounded-lg border border-slate-800 bg-slate-950 p-2">
                  <p className="text-xs font-medium text-slate-300">Group A (Baseline)</p>
                  <div className="mt-1 max-h-24 overflow-y-auto space-y-1 text-xs">
                    {publications.map((p) => (
                      <label key={p.id} className="flex items-center gap-1.5 text-slate-200">
                        <input
                          type="checkbox"
                          checked={groupAIds.includes(p.id)}
                          onChange={() => toggleGroupId(groupAIds, setGroupAIds, p.id)}
                        />
                        <span className="truncate">{p.project_title}</span>
                      </label>
                    ))}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-950 p-2">
                  <p className="text-xs font-medium text-slate-300">Group B (Revised)</p>
                  <div className="mt-1 max-h-24 overflow-y-auto space-y-1 text-xs">
                    {publications.map((p) => (
                      <label key={p.id} className="flex items-center gap-1.5 text-slate-200">
                        <input
                          type="checkbox"
                          checked={groupBIds.includes(p.id)}
                          onChange={() => toggleGroupId(groupBIds, setGroupBIds, p.id)}
                        />
                        <span className="truncate">{p.project_title}</span>
                      </label>
                    ))}
                  </div>
                </div>
              </div>
            )}

            <div>
              <label htmlFor="cmp-topic" className="block text-xs font-medium text-slate-300">
                Topic Filter (optional)
              </label>
              <input
                id="cmp-topic"
                value={topicFilter}
                onChange={(e) => setTopicFilter(e.target.value)}
                placeholder="e.g. tutorials"
                className="mt-1 min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
              />
            </div>

            <div>
              <label htmlFor="cmp-hook" className="block text-xs font-medium text-slate-300">
                Hook Filter &amp; Tolerance (h)
              </label>
              <div className="mt-1 flex gap-2">
                <input
                  id="cmp-hook"
                  value={hookFilter}
                  onChange={(e) => setHookFilter(e.target.value)}
                  placeholder="e.g. question"
                  className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100"
                />
                <input
                  aria-label="Age tolerance in hours"
                  type="number"
                  min={0}
                  max={72}
                  step={1}
                  value={toleranceHours}
                  onChange={(e) => setToleranceHours(Number(e.target.value))}
                  className="min-h-[40px] w-20 rounded-lg border border-slate-700 bg-slate-950 px-2 text-sm text-slate-100"
                />
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <label className="flex items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={dedupGroups}
                onChange={(e) => setDedupGroups(e.target.checked)}
              />
              Deduplicate same-project siblings (1 independent unit per content_group_id)
            </label>

            <Button type="submit" disabled={running || loading}>
              {running ? "Computing Cohort..." : "Run Cohort Comparison"}
            </Button>
          </div>
        </form>
      </Card>

      {activeRun ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold text-slate-50">{activeRun.title}</h2>
              <p className="text-xs text-slate-400">
                Regime: {activeRun.metric_regime} • Age {activeRun.age_bucket_hours}h ±{" "}
                {activeRun.tolerance_hours}h • {METRIC_LABELS[activeRun.primary_metric]}
              </p>
            </div>
            <div className="flex items-center gap-2">
              {activeRun.insufficient_cohort ? (
                <Badge tone="warn">
                  Insufficient Cohort (N &lt; 3 independent baseline groups)
                </Badge>
              ) : (
                <Badge tone="success">Cohort Size Valid (N &gt;= 3)</Badge>
              )}
              <Button
                type="button"
                variant="secondary"
                onClick={handleGenerateRecommendation}
                disabled={generatingRec || activeRun.included_posts.length === 0}
              >
                <Sparkles className="mr-1.5 h-4 w-4" aria-hidden="true" />
                {generatingRec ? "Generating..." : "Generate Rule Recommendation"}
              </Button>
            </div>
          </div>

          {activeRun.warnings.length > 0 && (
            <div className="rounded-lg border border-amber-500/40 bg-amber-950/30 p-3 text-xs text-amber-100 space-y-1">
              {activeRun.warnings.map((w, idx) => (
                <p key={idx} className="flex items-start gap-2">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-300" />
                  <span>{w}</span>
                </p>
              ))}
            </div>
          )}

          <div className="grid gap-4 md:grid-cols-3">
            <Card>
              <p className="text-xs font-medium text-slate-400">
                {activeRun.group_a_stats.group_name}
              </p>
              <p className="mt-1 text-2xl font-bold text-slate-50">
                {fmtStat(activeRun.group_a_stats.median, activeRun.metric_unit)}
              </p>
              <p className="mt-1 text-xs text-slate-300">
                Median across {activeRun.group_a_stats.independent_group_count} independent
                group(s) ({activeRun.group_a_stats.raw_post_count} post(s))
              </p>
              <p className="mt-1 text-[11px] text-slate-400">
                IQR: {fmtStat(activeRun.group_a_stats.iqr, activeRun.metric_unit)} (Q1{" "}
                {fmtStat(activeRun.group_a_stats.q1, activeRun.metric_unit)} – Q3{" "}
                {fmtStat(activeRun.group_a_stats.q3, activeRun.metric_unit)}) • Pooled Rate:{" "}
                {fmtStat(activeRun.group_a_stats.pooled_rate, activeRun.metric_unit)}
              </p>
            </Card>

            <Card>
              <p className="text-xs font-medium text-slate-400">
                {activeRun.group_b_stats.group_name}
              </p>
              <p className="mt-1 text-2xl font-bold text-sky-200">
                {fmtStat(activeRun.group_b_stats.median, activeRun.metric_unit)}
              </p>
              <p className="mt-1 text-xs text-slate-300">
                Median across {activeRun.group_b_stats.independent_group_count} independent
                group(s) ({activeRun.group_b_stats.raw_post_count} post(s))
              </p>
              <p className="mt-1 text-[11px] text-slate-400">
                IQR: {fmtStat(activeRun.group_b_stats.iqr, activeRun.metric_unit)} • Pooled Rate:{" "}
                {fmtStat(activeRun.group_b_stats.pooled_rate, activeRun.metric_unit)}
              </p>
            </Card>

            <Card>
              <p className="text-xs font-medium text-slate-400">Absolute vs Relative Difference</p>
              <p className="mt-1 text-2xl font-bold text-slate-50">
                {activeRun.absolute_diff !== null
                  ? `${activeRun.absolute_diff >= 0 ? "+" : ""}${activeRun.absolute_diff.toFixed(2)} ${activeRun.absolute_diff_unit}`
                  : "Unavailable"}
              </p>
              <p className="mt-1 text-xs text-slate-300">
                Relative:{" "}
                {activeRun.relative_change_pct !== null
                  ? `${activeRun.relative_change_pct >= 0 ? "+" : ""}${activeRun.relative_change_pct.toFixed(1)}%`
                  : `Unavailable (${activeRun.relative_change_reason ?? "baseline undefined"})`}
              </p>
              <p className="mt-1 text-[11px] text-slate-400">{activeRun.causal_disclaimer}</p>
            </Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="space-y-3 overflow-x-auto">
              <div className="flex items-center justify-between">
                <h3 className="flex items-center gap-2 text-sm font-semibold text-emerald-200">
                  <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                  Included Posts ({activeRun.included_posts.length})
                </h3>
                <span className="text-[11px] text-slate-400">{activeRun.tie_breaking_rule}</span>
              </div>
              <table className="w-full text-left text-xs text-slate-200">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    <th className="py-2 pr-2">Role</th>
                    <th className="py-2 pr-2">Project</th>
                    <th className="py-2 pr-2">Age / Rev</th>
                    <th className="py-2 pr-2">Value</th>
                    <th className="py-2">Trace</th>
                  </tr>
                </thead>
                <tbody>
                  {activeRun.included_posts.map((p) => (
                    <tr key={`${p.group_role}-${p.publication_id}`} className="border-b border-slate-900">
                      <td className="py-2 pr-2 uppercase text-[11px] text-slate-400">
                        {p.group_role}
                      </td>
                      <td className="py-2 pr-2 font-medium text-slate-100">{p.project_title}</td>
                      <td className="py-2 pr-2">
                        {p.actual_age_hours.toFixed(1)}h (rev #{p.snapshot_revision})
                      </td>
                      <td className="py-2 pr-2 font-mono">
                        {fmtStat(p.metric_value, activeRun.metric_unit)}
                      </td>
                      <td className="py-2">
                        <Link
                          href={p.source_link}
                          className="inline-flex items-center gap-1 text-sky-300 hover:underline"
                        >
                          Edit <ArrowRight className="h-3 w-3" />
                        </Link>
                      </td>
                    </tr>
                  ))}
                  {activeRun.included_posts.length === 0 && (
                    <tr>
                      <td colSpan={5} className="py-4 text-center text-slate-400">
                        No eligible posts matched all inclusion criteria.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </Card>

            <Card className="space-y-3 overflow-x-auto">
              <div className="flex items-center justify-between">
                <h3 className="flex items-center gap-2 text-sm font-semibold text-rose-200">
                  <XCircle className="h-4 w-4" aria-hidden="true" />
                  Excluded Ledger ({activeRun.excluded_posts.length})
                </h3>
                <span className="text-[11px] text-slate-400">Full audit trail</span>
              </div>
              <table className="w-full text-left text-xs text-slate-200">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    <th className="py-2 pr-2">Project</th>
                    <th className="py-2 pr-2">Primary Reason</th>
                    <th className="py-2">Detail</th>
                  </tr>
                </thead>
                <tbody>
                  {activeRun.excluded_posts.map((ex) => (
                    <tr key={ex.publication_id} className="border-b border-slate-900">
                      <td className="py-2 pr-2 font-medium">{ex.project_title}</td>
                      <td className="py-2 pr-2">
                        <Badge tone="neutral">{ex.primary_exclusion_reason}</Badge>
                      </td>
                      <td className="py-2 text-slate-300">{ex.detail}</td>
                    </tr>
                  ))}
                  {activeRun.excluded_posts.length === 0 && (
                    <tr>
                      <td colSpan={3} className="py-4 text-center text-slate-400">
                        Zero excluded posts on this platform.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </Card>
          </div>
        </div>
      ) : (
        <Card className="flex items-center gap-3 text-sm text-slate-300">
          <Info className="h-5 w-5 text-sky-400 shrink-0" />
          <span>
            No cohort comparison runs saved yet in {workspace}. Select a focal post or groups above
            and click Run Cohort Comparison.
          </span>
        </Card>
      )}

      {savedRuns.length > 1 && (
        <Card className="space-y-2">
          <h3 className="text-sm font-semibold text-slate-200">Recent Saved Comparisons</h3>
          <div className="flex flex-wrap gap-2">
            {savedRuns.map((run) => (
              <button
                key={run.id}
                type="button"
                onClick={() => setActiveRun(run)}
                className={`rounded-lg border px-3 py-1.5 text-xs ${
                  activeRun?.id === run.id
                    ? "border-sky-400 bg-sky-400/15 text-sky-200"
                    : "border-slate-800 bg-slate-950 text-slate-300 hover:bg-slate-900"
                }`}
              >
                {run.title} ({run.age_bucket_hours}h)
              </button>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
