"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { BarChart3, ExternalLink, Filter, Info, Layers, RefreshCw, Target } from "lucide-react";
import {
  api,
  ApiError,
  type AnalyticsPostRow,
  type AnalyticsSummaryResponse,
  type PlatformType,
} from "@/lib/api";
import { Badge, Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { CsvImporterCard } from "@/components/CsvImporterCard";

type TrendMetricKey =
  | "engagement_rate_by_views_pct"
  | "avg_percentage_watched"
  | "views"
  | "attributed_followers_gained";

const TREND_METRIC_LABELS: Record<TrendMetricKey, { label: string; unit: string }> = {
  engagement_rate_by_views_pct: { label: "Engagement Rate by Views", unit: "%" },
  avg_percentage_watched: { label: "Average % Watched (Replays >100%)", unit: "%" },
  views: { label: "Views", unit: "views" },
  attributed_followers_gained: { label: "Attributed Followers Gained", unit: "followers" },
};

const GOAL_LABELS: Record<string, { title: string; focus: string }> = {
  follower_growth: {
    title: "Primary Goal: Follower Growth",
    focus: "Focus KPIs: Follower Conversion Rate & Production Efficiency (Followers / Unique Hour).",
  },
  retention_depth: {
    title: "Primary Goal: Retention Depth",
    focus: "Focus KPIs: Average % Watched (loops flagged >100%) & YT Stayed-to-Watch / IG Skip Rate.",
  },
  share_reach: {
    title: "Primary Goal: Share & Reach",
    focus: "Focus KPIs: Share Rate & Engagement Rate by Views across your target age bucket.",
  },
};

function formatKpiValue(val: number | null, unit: string): string {
  if (val === null || Number.isNaN(val)) return "Unavailable";
  if (unit === "%") return `${val.toFixed(2)}%`;
  if (unit === "followers/hour") return `${val.toFixed(2)} /hr`;
  return val.toLocaleString(undefined, { maximumFractionDigits: 2 });
}

export default function AnalyticsDashboardPage() {
  const [workspace, setWorkspace] = useState<"personal" | "demo">("personal");
  const [platform, setPlatform] = useState<"all" | PlatformType>("all");
  const [ageBucket, setAgeBucket] = useState<number>(48);
  const [toleranceHours, setToleranceHours] = useState<number>(12);
  const [dateFrom, setDateFrom] = useState<string>("");
  const [dateTo, setDateTo] = useState<string>("");

  const [trendMetric, setTrendMetric] = useState<TrendMetricKey>("engagement_rate_by_views_pct");
  const [selectedPubId, setSelectedPubId] = useState<string | null>(null);

  const [summary, setSummary] = useState<AnalyticsSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadSummary = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getAnalyticsSummary({
        workspace,
        platform,
        age_bucket_hours: ageBucket,
        tolerance_hours: toleranceHours,
        date_from: dateFrom.trim() || undefined,
        date_to: dateTo.trim() || undefined,
      });
      setSummary(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load analytics summary.");
    } finally {
      setLoading(false);
    }
  }, [workspace, platform, ageBucket, toleranceHours, dateFrom, dateTo]);

  useEffect(() => {
    void loadSummary();
  }, [loadSummary]);

  const rowByPubId = useMemo(() => {
    const m = new Map<string, AnalyticsPostRow>();
    for (const r of summary?.post_rows ?? []) m.set(r.publication_id, r);
    return m;
  }, [summary]);

  const chartPoints = useMemo(() => {
    if (!summary) return [];
    return summary.trend_series.points
      .map((pt) => {
        const raw = pt[trendMetric];
        return {
          ...pt,
          metricValue: typeof raw === "number" ? raw : null,
        };
      })
      .filter((pt) => pt.metricValue !== null);
  }, [summary, trendMetric]);

  const maxChartVal = useMemo(() => {
    if (chartPoints.length === 0) return 10;
    const m = Math.max(...chartPoints.map((p) => p.metricValue ?? 0));
    return m > 0 ? m * 1.15 : 10;
  }, [chartPoints]);

  const selectedPointDetail = selectedPubId ? rowByPubId.get(selectedPubId) ?? null : null;
  const goalMeta = GOAL_LABELS[summary?.goal ?? "follower_growth"] ?? GOAL_LABELS.follower_growth;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <BarChart3 className="h-5 w-5 text-sky-300" aria-hidden="true" />
            <h1 className="text-2xl font-bold tracking-tight text-slate-50">
              Performance &amp; Imports
            </h1>
          </div>
          <p className="mt-1 text-sm text-slate-300">
            Fixed-age post analytics separated strictly by platform &amp; metric regime, paired
            with dry-run CSV ingestion and non-double-counted edit effort.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div
            role="group"
            aria-label="Workspace selector"
            className="inline-flex rounded-lg border border-slate-800 bg-slate-950 p-1 text-xs"
          >
            <button
              type="button"
              onClick={() => setWorkspace("personal")}
              className={`min-h-[34px] rounded-md px-3 py-1 font-medium ${
                workspace === "personal"
                  ? "bg-sky-400/20 text-sky-200"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              Personal Workspace
            </button>
            <button
              type="button"
              onClick={() => setWorkspace("demo")}
              className={`min-h-[34px] rounded-md px-3 py-1 font-medium ${
                workspace === "demo"
                  ? "bg-amber-400/20 text-amber-200"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              Demo (Synthetic)
            </button>
          </div>
          <a
            href="#csv-importer"
            className="inline-flex min-h-[38px] items-center rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
          >
            Jump to CSV Importer
          </a>
          <Button type="button" variant="secondary" size="sm" onClick={() => void loadSummary()}>
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Refresh
          </Button>
        </div>
      </div>

      {/* Goal Banner */}
      <Card className="flex flex-wrap items-center justify-between gap-3 border-sky-500/30 bg-sky-950/20">
        <div className="flex items-start gap-3">
          <Target className="mt-0.5 h-4 w-4 shrink-0 text-sky-300" aria-hidden="true" />
          <div>
            <p className="text-xs font-semibold text-sky-100">{goalMeta.title}</p>
            <p className="text-xs text-slate-300">{goalMeta.focus}</p>
          </div>
        </div>
        <Badge tone={workspace === "demo" ? "warn" : "success"}>
          {workspace === "demo" ? "Isolated Synthetic Demo Data" : "Personal Creator Data"}
        </Badge>
      </Card>

      {/* Filters Toolbar */}
      <Card>
        <div role="search">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void loadSummary();
            }}
            aria-label="Analytics filters"
            className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5"
          >
            <div>
              <label htmlFor="filter-platform" className="mb-1 block text-xs font-medium text-slate-300">
                Platform View
              </label>
              <select
                id="filter-platform"
                name="platform"
                data-testid="filter-platform"
                value={platform}
                onChange={(e) => setPlatform(e.target.value as "all" | PlatformType)}
                className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100"
              >
                <option value="all">All (Separated by Platform)</option>
                <option value="youtube_shorts">YouTube Shorts only</option>
                <option value="instagram_reels">Instagram Reels only</option>
              </select>
            </div>

            <div>
              <label htmlFor="filter-age-bucket" className="mb-1 block text-xs font-medium text-slate-300">
                Fixed Age Bucket
              </label>
              <select
                id="filter-age-bucket"
                name="age_bucket_hours"
                data-testid="filter-age-bucket"
                value={ageBucket}
                onChange={(e) => setAgeBucket(Number.parseInt(e.target.value, 10))}
                className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100"
              >
                <option value={6}>6 hours</option>
                <option value={12}>12 hours</option>
                <option value={24}>24 hours (1d)</option>
                <option value={48}>48 hours (2d)</option>
                <option value={72}>72 hours (3d)</option>
                <option value={168}>168 hours (7d)</option>
                <option value={336}>336 hours (14d)</option>
                <option value={720}>720 hours (30d)</option>
              </select>
            </div>

            <div>
              <label htmlFor="filter-tolerance" className="mb-1 block text-xs font-medium text-slate-300">
                Age Tolerance Window
              </label>
              <select
                id="filter-tolerance"
                name="tolerance_hours"
                value={toleranceHours}
                onChange={(e) => setToleranceHours(Number.parseFloat(e.target.value))}
                className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100"
              >
                <option value={6}>±6 hours</option>
                <option value={12}>±12 hours (Default)</option>
                <option value={24}>±24 hours</option>
              </select>
            </div>

            <div>
              <label htmlFor="filter-date-from" className="mb-1 block text-xs font-medium text-slate-300">
                Published From (UTC)
              </label>
              <input
                id="filter-date-from"
                type="date"
                value={dateFrom}
                onChange={(e) => setDateFrom(e.target.value)}
                className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100"
              />
            </div>

            <div>
              <label htmlFor="filter-date-to" className="mb-1 block text-xs font-medium text-slate-300">
                Published To (UTC)
              </label>
              <div className="flex gap-2">
                <input
                  id="filter-date-to"
                  type="date"
                  value={dateTo}
                  onChange={(e) => setDateTo(e.target.value)}
                  className="min-h-[40px] w-full rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100"
                />
                <Button type="submit" size="sm" aria-label="Apply analytics filters" title="Apply analytics filters">
                  <Filter className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </div>
            </div>
          </form>
        </div>
      </Card>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-4 text-xs text-rose-200"
        >
          {error}
        </div>
      )}

      {loading && !summary ? (
        <Card className="p-6 text-sm text-slate-300">Loading analytics from local database...</Card>
      ) : summary ? (
        <>
          {/* Unique Effort Deduplication Card */}
          <Card data-testid="effort-dedup-card" className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Layers className="h-4 w-4 text-emerald-300" aria-hidden="true" />
                <h2 className="text-sm font-semibold text-slate-100">
                  Cross-Platform Production Effort Deduplication
                </h2>
              </div>
              <Badge tone="neutral">Age Bucket: {summary.age_bucket_hours}h (±{summary.tolerance_hours}h)</Badge>
            </div>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                <p className="text-[11px] text-slate-400">Unique Edits Published</p>
                <p className="mt-1 text-lg font-bold text-slate-100">
                  {summary.effort_dedup_summary.unique_edit_versions_published}
                </p>
              </div>
              <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                <p className="text-[11px] text-slate-400">Unique Edit Production Hours</p>
                <p className="mt-1 text-lg font-bold text-emerald-300" data-testid="unique-production-hours">
                  {summary.effort_dedup_summary.unique_production_hours.toFixed(2)}h
                </p>
                <p className="text-[10px] text-slate-400">Shared edit effort included</p>
              </div>
              <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                <p className="text-[11px] text-slate-400">Platform Packaging Hours</p>
                <p className="mt-1 text-lg font-bold text-slate-100">
                  {summary.effort_dedup_summary.platform_packaging_hours.toFixed(2)}h
                </p>
                <p className="text-[10px] text-slate-400">Tracked separately</p>
              </div>
              <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                <p className="text-[11px] text-slate-400">
                  Gain Actions (Overlap Possible)
                </p>
                <p className="mt-1 text-lg font-bold text-slate-100" data-testid="combined-followers">
                  {summary.effort_dedup_summary.combined_attributed_followers ?? "Unavailable"}
                </p>
                <p className="text-[10px] text-slate-400">
                  YT Subs:{" "}
                  {summary.effort_dedup_summary.youtube_attributed_subscribers ?? "—"} • IG
                  Follows: {summary.effort_dedup_summary.instagram_attributed_follows ?? "—"}
                </p>
              </div>
              <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                <p className="text-[11px] text-slate-400">Gain Actions / Unique Edit Hr</p>
                <p className="mt-1 text-lg font-bold text-sky-300" data-testid="combined-fph">
                  {summary.effort_dedup_summary.combined_followers_per_unique_hour !== null
                    ? `${summary.effort_dedup_summary.combined_followers_per_unique_hour.toFixed(2)} /hr`
                    : "Unavailable"}
                </p>
                <p className="text-[10px] text-slate-400">Uses shared edit hours only</p>
              </div>
            </div>
            <p className="text-[11px] text-slate-400">
              {summary.effort_dedup_summary.combined_gain_overlap_note ??
                "Platform gain actions sum (Instagram Follows + YouTube Subscribers Gained); same person may follow across platforms (not unique people)."}{" "}
              {summary.effort_dedup_summary.effort_inclusion_note ??
                summary.effort_dedup_summary.rule_note}
            </p>
          </Card>

          {/* Platform-Separated KPI Sections */}
          <div className="space-y-4">
            {Object.entries(summary.platforms).map(([platKey, platSection]) => (
              <Card key={platKey} data-testid={`platform-section-${platKey}`} className="space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <Badge tone={platKey === "youtube_shorts" ? "accent" : "warn"}>
                        {platKey === "youtube_shorts" ? "YouTube Shorts" : "Instagram Reels"}
                      </Badge>
                      <h2 className="text-base font-semibold text-slate-100">
                        {platKey === "youtube_shorts"
                          ? "YouTube Shorts KPIs (Separated Platform Metrics)"
                          : "Instagram Reels KPIs (Separated Platform Metrics)"}
                      </h2>
                    </div>
                    <p className="mt-1 text-xs text-slate-400">{platSection.metric_regime_note}</p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <Badge tone="neutral">Eligible posts: {platSection.eligible_publications}</Badge>
                    <Badge tone="neutral">
                      Views:{" "}
                      {typeof platSection.total_views === "number"
                        ? platSection.total_views.toLocaleString()
                        : "—"}
                    </Badge>
                    {platKey === "youtube_shorts" && (
                      <Badge tone="accent">
                        Engaged Views:{" "}
                        {typeof platSection.total_engaged_views === "number"
                          ? platSection.total_engaged_views.toLocaleString()
                          : "Not reported"}
                      </Badge>
                    )}
                    {platKey === "instagram_reels" && (
                      <Badge tone="warn">
                        IG Reach:{" "}
                        {typeof platSection.total_reach === "number"
                          ? platSection.total_reach.toLocaleString()
                          : "Not reported"}
                      </Badge>
                    )}
                  </div>
                </div>

                {platSection.eligible_publications === 0 ? (
                  <p className="rounded-lg border border-dashed border-slate-800 p-4 text-xs text-slate-400">
                    No eligible {platKey === "youtube_shorts" ? "YouTube Shorts" : "Instagram Reels"}{" "}
                    publications have an active snapshot matching the {summary.age_bucket_hours}h
                    (±{summary.tolerance_hours}h) age bucket. Check Excluded Publications below or
                    import a snapshot via CSV / Project Studio.
                  </p>
                ) : (
                  <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                    {platSection.kpis.map((kpi) => (
                      <div
                        key={kpi.key}
                        data-testid={`kpi-${platKey}-${kpi.key}`}
                        className="flex flex-col justify-between rounded-xl border border-slate-800 bg-slate-950/70 p-3.5"
                      >
                        <div>
                          <p className="text-[11px] font-medium text-slate-400">{kpi.label}</p>
                          <p
                            className={`mt-1 text-xl font-bold ${
                              kpi.value === null ? "text-slate-400 text-sm" : "text-slate-50"
                            }`}
                          >
                            {formatKpiValue(kpi.value, kpi.unit)}
                          </p>
                        </div>
                        <div className="mt-3 space-y-1 border-t border-slate-800/80 pt-2 text-[10px] text-slate-400">
                          <p>
                            Eligible: <span className="text-slate-200">{kpi.eligible_count}</span>
                            {kpi.numerator_total !== null && kpi.denominator_total !== null && (
                              <>
                                {" "}
                                ({kpi.numerator_total.toLocaleString()} /{" "}
                                {kpi.denominator_total.toLocaleString()})
                              </>
                            )}
                          </p>
                          <p className="font-mono text-[10px] text-slate-400" title={kpi.formula}>
                            {kpi.formula}
                          </p>
                          {kpi.value === null && kpi.unavailable_reason && (
                            <p className="text-amber-300">Reason: {kpi.unavailable_reason}</p>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </Card>
            ))}
          </div>

          {/* Trend Series Chart (Post Publication Date != Account Growth) */}
          <Card className="space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-slate-100">
                  Post Performance Trend by Publication Date ({summary.age_bucket_hours}h Bucket)
                </h2>
                <p className="mt-1 flex items-center gap-1.5 text-xs text-slate-400">
                  <Info className="h-3.5 w-3.5 shrink-0 text-sky-300" aria-hidden="true" />
                  <span>{summary.trend_series.y_axis_note}</span>
                </p>
              </div>
              <div>
                <label htmlFor="trend-metric-select" className="mr-2 text-xs text-slate-300">
                  Metric:
                </label>
                <select
                  id="trend-metric-select"
                  value={trendMetric}
                  onChange={(e) => setTrendMetric(e.target.value as TrendMetricKey)}
                  className="min-h-[36px] rounded-lg border border-slate-700 bg-slate-900 px-3 text-xs text-slate-100"
                >
                  {Object.entries(TREND_METRIC_LABELS).map(([k, meta]) => (
                    <option key={k} value={k}>
                      {meta.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {chartPoints.length === 0 ? (
              <div className="rounded-lg border border-dashed border-slate-800 p-6 text-center text-xs text-slate-400">
                No eligible points to chart for the selected filters and metric.
              </div>
            ) : (
              <div className="space-y-3">
                <div className="overflow-x-auto rounded-lg border border-slate-800 bg-slate-950/80 p-4">
                  <svg
                    role="group"
                    aria-label={`${TREND_METRIC_LABELS[trendMetric].label} grouped by post publication date`}
                    viewBox="0 0 720 220"
                    className="h-52 w-full min-w-[520px]"
                  >
                    {/* Y grid lines */}
                    {[0, 0.25, 0.5, 0.75, 1].map((frac) => {
                      const y = 180 - frac * 150;
                      const labelVal = (maxChartVal * frac).toFixed(
                        trendMetric === "views" || trendMetric === "attributed_followers_gained" ? 0 : 1,
                      );
                      return (
                        <g key={frac}>
                          <line x1={55} y1={y} x2={690} y2={y} stroke="#1e293b" strokeWidth={1} />
                          <text x={48} y={y + 4} textAnchor="end" fill="#94a3b8" fontSize={10}>
                            {labelVal}
                          </text>
                        </g>
                      );
                    })}
                    {/* Points by publication index */}
                    {chartPoints.map((pt, idx) => {
                      const x =
                        chartPoints.length === 1
                          ? 370
                          : 75 + (idx / (chartPoints.length - 1)) * 595;
                      const y = 180 - ((pt.metricValue ?? 0) / maxChartVal) * 150;
                      const isYt = pt.platform === "youtube_shorts";
                      const isSelected = selectedPubId === pt.publication_id;
                      return (
                        <g key={pt.publication_id}>
                          <text x={x} y={205} textAnchor="middle" fill="#94a3b8" fontSize={10}>
                            {pt.date}
                          </text>
                          {isYt ? (
                            <circle
                              cx={x}
                              cy={y}
                              r={isSelected ? 8 : 6}
                              fill={isSelected ? "#7dd3fc" : "#38bdf8"}
                              stroke="#0f172a"
                              strokeWidth={2}
                              tabIndex={0}
                              role="button"
                              aria-label={`${pt.project_title} (${pt.platform}, ${pt.date}): ${pt.metricValue} ${TREND_METRIC_LABELS[trendMetric].unit}`}
                              onClick={() => setSelectedPubId(pt.publication_id)}
                              onKeyDown={(e) => {
                                if (e.key === "Enter" || e.key === " ") {
                                  e.preventDefault();
                                  setSelectedPubId(pt.publication_id);
                                }
                              }}
                              className="cursor-pointer outline-none"
                            >
                              <title>
                                {`${pt.project_title} (YT ${pt.date}): ${pt.metricValue} ${TREND_METRIC_LABELS[trendMetric].unit}`}
                              </title>
                            </circle>
                          ) : (
                            <rect
                              x={x - (isSelected ? 7 : 5)}
                              y={y - (isSelected ? 7 : 5)}
                              width={isSelected ? 14 : 10}
                              height={isSelected ? 14 : 10}
                              fill={isSelected ? "#fcd34d" : "#f59e0b"}
                              stroke="#0f172a"
                              strokeWidth={2}
                              tabIndex={0}
                              role="button"
                              aria-label={`${pt.project_title} (${pt.platform}, ${pt.date}): ${pt.metricValue} ${TREND_METRIC_LABELS[trendMetric].unit}`}
                              onClick={() => setSelectedPubId(pt.publication_id)}
                              onKeyDown={(e) => {
                                if (e.key === "Enter" || e.key === " ") {
                                  e.preventDefault();
                                  setSelectedPubId(pt.publication_id);
                                }
                              }}
                              className="cursor-pointer outline-none"
                            >
                              <title>
                                {`${pt.project_title} (IG ${pt.date}): ${pt.metricValue} ${TREND_METRIC_LABELS[trendMetric].unit}`}
                              </title>
                            </rect>
                          )}
                        </g>
                      );
                    })}
                  </svg>
                  <div className="mt-2 flex flex-wrap items-center gap-4 text-[11px] text-slate-400">
                    <span className="inline-flex items-center gap-1.5">
                      <span className="inline-block h-2.5 w-2.5 rounded-full bg-sky-400" /> Circle = YouTube Shorts
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <span className="inline-block h-2.5 w-2.5 bg-amber-500" /> Square = Instagram Reels
                    </span>
                    <span>Click any marker to inspect snapshot &amp; jump to source project.</span>
                  </div>
                </div>

                {selectedPointDetail && (
                  <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-sky-500/40 bg-sky-950/20 p-3 text-xs">
                    <div>
                      <p className="font-semibold text-slate-100">
                        {selectedPointDetail.project_title} (Edit v{selectedPointDetail.edit_version_number}) —{" "}
                        {selectedPointDetail.platform}
                      </p>
                      <p className="text-slate-300">
                        Published {selectedPointDetail.published_date} • Rev #{selectedPointDetail.revision_number} •
                        Views: {selectedPointDetail.views ?? "—"} • ER:{" "}
                        {selectedPointDetail.engagement_rate_by_views_pct ?? "—"}% • Avg Watch:{" "}
                        {selectedPointDetail.avg_percentage_watched ?? "—"}%
                      </p>
                    </div>
                    <Link
                      href={`/projects/${selectedPointDetail.project_id}#publications-panel`}
                      className="inline-flex items-center gap-1 rounded-md border border-sky-400/50 bg-sky-400/10 px-3 py-1.5 text-xs font-medium text-sky-200 hover:bg-sky-400/20"
                    >
                      Inspect Source &amp; Revisions
                      <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                    </Link>
                  </div>
                )}
              </div>
            )}
          </Card>

          {/* Accessible Eligible Posts Table (Modern Web Guidance responsive-table) */}
          <Card className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 id="eligible-posts-heading" className="text-base font-semibold text-slate-100">
                Publication KPI Drill-Down Table ({summary.post_rows.length})
              </h2>
              <span className="text-xs text-slate-400">
                Showing active snapshots in {summary.age_bucket_hours}h ± {summary.tolerance_hours}h bucket
              </span>
            </div>

            <div
              tabIndex={0}
              role="region"
              aria-labelledby="eligible-posts-heading"
              className="max-h-[420px] overflow-auto rounded-lg border border-slate-800"
            >
              <table className="w-full text-left text-xs">
                <caption className="sr-only">
                  Eligible publication KPIs with active fixed-age snapshot revisions and edit source links
                </caption>
                <thead className="sticky top-0 z-10 bg-slate-900 text-[11px] text-slate-300">
                  <tr>
                    <th scope="col" className="px-3 py-2.5">Project &amp; Edit</th>
                    <th scope="col" className="px-3 py-2.5">Platform / Regime</th>
                    <th scope="col" className="px-3 py-2.5">Age / Rev</th>
                    <th scope="col" className="px-3 py-2.5">Views (Engaged / Reach)</th>
                    <th scope="col" className="px-3 py-2.5">ER %</th>
                    <th scope="col" className="px-3 py-2.5">Conv %</th>
                    <th scope="col" className="px-3 py-2.5">Avg % Watched</th>
                    <th scope="col" className="px-3 py-2.5">Share %</th>
                    <th scope="col" className="px-3 py-2.5">Followers / Hr</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/80 text-slate-200">
                  {summary.post_rows.map((row) => (
                    <tr key={row.publication_id} data-testid={`analytics-post-row-${row.publication_id}`}>
                      <th scope="row" className="px-3 py-2.5 font-normal">
                        <Link
                          href={`/projects/${row.project_id}#publications-panel`}
                          className="font-semibold text-sky-300 hover:text-sky-200 hover:underline"
                        >
                          {row.project_title} (v{row.edit_version_number})
                        </Link>
                        <div className="text-[11px] text-slate-400">
                          {row.account_label} • {row.published_date} • {row.logged_production_hours.toFixed(2)}h edit
                        </div>
                      </th>
                      <td className="px-3 py-2.5">
                        <Badge tone={row.platform === "youtube_shorts" ? "accent" : "warn"}>
                          {row.platform === "youtube_shorts" ? "YouTube Shorts" : "Instagram Reels"}
                        </Badge>
                        <div className="mt-0.5 font-mono text-[10px] text-slate-400">{row.metric_regime}</div>
                      </td>
                      <td className="px-3 py-2.5 font-mono text-[11px]">
                        {row.post_age_hours.toFixed(1)}h • Rev #{row.revision_number}
                      </td>
                      <td className="px-3 py-2.5">
                        {row.views?.toLocaleString() ?? "—"}
                        {row.yt_engaged_views !== null && (
                          <div className="text-[10px] text-sky-300">
                            Engaged: {row.yt_engaged_views.toLocaleString()}
                          </div>
                        )}
                        {row.ig_reach !== null && (
                          <div className="text-[10px] text-amber-300">
                            Reach: {row.ig_reach.toLocaleString()}
                          </div>
                        )}
                      </td>
                      <td className="px-3 py-2.5 font-semibold">
                        {row.engagement_rate_by_views_pct !== null ? (
                          `${row.engagement_rate_by_views_pct.toFixed(2)}%`
                        ) : (
                          <span className="text-slate-400" title={row.null_reasons.engagement_rate_by_views}>
                            —
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2.5">
                        {row.follower_conversion_rate_pct !== null
                          ? `${row.follower_conversion_rate_pct.toFixed(2)}%`
                          : "—"}
                      </td>
                      <td className="px-3 py-2.5">
                        {row.avg_percentage_watched !== null ? (
                          <div className="flex items-center gap-1">
                            <span>{row.avg_percentage_watched.toFixed(1)}%</span>
                            {row.includes_replays_likely && (
                              <Badge tone="accent">Replays</Badge>
                            )}
                          </div>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="px-3 py-2.5">
                        {row.share_rate_pct !== null ? `${row.share_rate_pct.toFixed(2)}%` : "—"}
                      </td>
                      <td className="px-3 py-2.5">
                        {row.followers_per_production_hour !== null
                          ? `${row.followers_per_production_hour.toFixed(2)}`
                          : "—"}
                      </td>
                    </tr>
                  ))}
                  {summary.post_rows.length === 0 && (
                    <tr>
                      <td colSpan={9} className="px-3 py-4 text-center text-slate-400">
                        No publications match the current workspace, platform, age bucket, and date filters.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>

          {/* Excluded Publications Transparency Section */}
          {summary.excluded_rows.length > 0 && (
            <Card className="space-y-3">
              <h2 className="text-sm font-semibold text-slate-200">
                Excluded Publications ({summary.excluded_rows.length})
              </h2>
              <p className="text-xs text-slate-400">
                Publications excluded cleanly from the {summary.age_bucket_hours}h (±
                {summary.tolerance_hours}h) aggregate — never filled in with inferred metrics.
              </p>
              <div className="space-y-1.5">
                {summary.excluded_rows.map((ex) => (
                  <div
                    key={ex.publication_id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2 text-xs"
                  >
                    <div>
                      <Link
                        href={`/projects/${ex.project_id}#publications-panel`}
                        className="font-semibold text-sky-300 hover:underline"
                      >
                        {ex.project_title}
                      </Link>{" "}
                      <span className="text-slate-400">
                        ({ex.platform} • {ex.account_label})
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone="neutral">{ex.exclusion_reason}</Badge>
                      <span className="text-[11px] text-slate-400">{ex.detail}</span>
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </>
      ) : null}

      {/* CSV Dry-Run Importer Wizard */}
      <CsvImporterCard onImported={() => void loadSummary()} />
    </div>
  );
}
