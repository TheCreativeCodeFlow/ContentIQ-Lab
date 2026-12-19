import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AppShell } from "@/components/AppShell";
import CohortComparatorPage from "@/app/compare/page";
import ExperimentsLabPage from "@/app/experiments/page";
import WeeklyPlannerPage from "@/app/planner/page";
import PortableReportsPage from "@/app/reports/page";

const pushMock = vi.fn();

vi.mock("next/navigation", () => ({
  usePathname: () => "/compare",
  useRouter: () => ({ push: pushMock }),
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = (await importOriginal()) as Record<string, unknown>;
  return {
    ...actual,
    api: {
      listPublications: vi.fn().mockResolvedValue([]),
      listCohortComparisons: vi.fn().mockResolvedValue({
        items: [
          {
            id: "cmp-1",
            workspace: "personal",
            title: "24h Cohort Audit",
            comparison_mode: "focal_post",
            goal: "follower_growth",
            primary_metric: "follower_conversion_rate_pct",
            metric_unit: "%",
            platform: "youtube_shorts",
            metric_regime: "yt_post_2025_03_31",
            account_label: null,
            age_bucket_hours: 24,
            tolerance_hours: 12,
            insufficient_cohort: true,
            group_a_stats: {
              group_name: "Baseline",
              raw_post_count: 2,
              independent_group_count: 2,
              median: 1.0,
              q1: 0.9,
              q3: 1.1,
              iqr: 0.2,
              min_value: 0.8,
              max_value: 1.2,
              pooled_rate: 1.0,
              pooled_numerator: 20,
              pooled_denominator: 2000,
              unit: "%",
            },
            group_b_stats: {
              group_name: "Focal",
              raw_post_count: 1,
              independent_group_count: 1,
              median: 1.5,
              q1: 1.5,
              q3: 1.5,
              iqr: 0,
              min_value: 1.5,
              max_value: 1.5,
              pooled_rate: 1.5,
              pooled_numerator: 15,
              pooled_denominator: 1000,
              unit: "%",
            },
            absolute_diff: 0.5,
            absolute_diff_unit: "percentage_points",
            relative_change_pct: 50.0,
            relative_change_reason: null,
            tie_breaking_rule: "Closest to target age bucket",
            tolerance_boundary_note: "|age - bucket| <= tolerance",
            causal_disclaimer: "Observational comparison only.",
            warnings: ["Baseline contains only 2 independent groups (< 3)."],
            definition: {},
            included_posts: [],
            excluded_posts: [
              {
                publication_id: "pub-ex",
                project_id: "proj-ex",
                content_group_id: "grp-ex",
                project_title: "Different Age Clip",
                platform: "youtube_shorts",
                account_label: "yt_main",
                metric_regime: "yt_post_2025_03_31",
                primary_exclusion_reason: "missing_age_bucket",
                all_exclusion_reasons: ["missing_age_bucket"],
                detail: "Missing 24h snapshot.",
                source_link: "/projects/proj-ex?edit=e1",
              },
            ],
            input_snapshot_revisions: {},
            created_at: "2026-12-19T00:00:00Z",
          },
        ],
        total: 1,
        limit: 20,
        offset: 0,
      }),
      runCohortComparison: vi.fn(),
      generateRecommendation: vi.fn(),
      listRecommendations: vi.fn().mockResolvedValue({
        items: [
          {
            id: "rec-1",
            workspace: "personal",
            comparison_run_id: "cmp-1",
            edit_version_id: "edit-1",
            publication_id: "pub-1",
            category: "opening_silence_trim",
            title: "Trim 650ms initial dead air",
            observation: "Initial silence > 400ms",
            recommended_action: "Cut first 650ms",
            target_metric: "follower_conversion_rate_pct",
            estimated_effort_minutes: 15,
            selection_rules: {},
            evidence_links: [],
            uncertainty_note: "Observational only",
            decision_status: "proposed",
            decision_notes: null,
            decided_at: null,
            created_at: "2026-12-19T00:00:00Z",
            updated_at: "2026-12-19T00:00:00Z",
          },
        ],
        total: 1,
        limit: 50,
        offset: 0,
      }),
      listExperiments: vi.fn().mockResolvedValue({
        items: [
          {
            id: "exp-1",
            workspace: "personal",
            recommendation_id: "rec-1",
            baseline_edit_id: "edit-1",
            revised_edit_id: null,
            baseline_comparison_id: "cmp-1",
            title: "Hook Trim Test",
            hypothesis_statement: "Trimming dead air increases conversion.",
            intended_change: "Remove first 650ms pause.",
            primary_metric: "follower_conversion_rate_pct",
            expected_direction: "increase",
            baseline_value: 1.0,
            eligibility_criteria: {},
            observation_window_hours: 24,
            tolerance_hours: 12,
            min_evidence_count: 2,
            practical_effect_threshold: 0.25,
            stopping_rule: "Wait 24h",
            plan_version: 1,
            locked_plan: { title: "Hook Trim Test" },
            plan_locked_at: "2026-12-19T00:00:00Z",
            actual_changes_made: "Cut 650ms",
            linked_publication_ids: [],
            deviations_note: null,
            suggestion_implemented: true,
            status: "evaluated",
            latest_outcome: {
              id: "out-1",
              experiment_id: "exp-1",
              evaluation_version: 1,
              verdict: "inconclusive",
              observed_direction: "improved",
              evidence_strength: "weak",
              baseline_value: 1.0,
              revised_value: 1.4,
              absolute_delta: 0.4,
              relative_change_pct: 40.0,
              uncertainty_note: "Needs more evidence.",
              confounders_detected: [],
              input_snapshot_revisions: {},
              is_stale: true,
              stale_reason: "Source snapshot updated to rev #2.",
              sample_size_baseline: 2,
              sample_size_revised: 1,
              evaluated_at: "2026-12-19T01:00:00Z",
            },
            outcomes: [],
            created_at: "2026-12-19T00:00:00Z",
            updated_at: "2026-12-19T01:00:00Z",
          },
        ],
        total: 1,
        limit: 50,
        offset: 0,
      }),
      getWeeklyPlan: vi.fn().mockResolvedValue({
        id: "plan-1",
        workspace: "personal",
        week_start_date: "2026-12-14",
        week_end_date: "2026-12-20",
        timezone: "UTC",
        budget_minutes: 360,
        availability_json: {},
        notes: null,
        compliance: {
          budget_minutes: 360,
          zero_capacity_week: false,
          raw_allocated_minutes: 405,
          dedup_allocated_minutes: 405,
          shared_edit_dedup_savings_minutes: 0,
          remaining_minutes: -45,
          over_budget: true,
          excess_minutes: 45,
          actual_logged_minutes: 0,
          completed_tasks_count: 0,
          total_active_tasks_count: 1,
          scheduled_minutes: 405,
          unscheduled_minutes: 0,
          overrun_warning: "Overrun warning: deduplicated planned effort (405 min) exceeds weekly budget (360 min) by 45 min.",
          dedup_explanation: "No duplicate shared-edit production tasks detected.",
        },
        tasks: [
          {
            id: "task-1",
            weekly_plan_id: "plan-1",
            project_id: null,
            edit_version_id: null,
            experiment_id: null,
            publication_id: null,
            resolved_edit_version_id: null,
            task_type: "packaging",
            title: "YT Shorts Packaging",
            scheduled_date: "2026-12-18",
            priority: 2,
            estimated_minutes: 405,
            actual_minutes: null,
            status: "scheduled",
            carry_over_from_task_id: null,
            notes: null,
            sort_order: 1,
            is_dedup_shadowed: false,
            dedup_note: null,
            created_at: "2026-12-19T00:00:00Z",
            updated_at: "2026-12-19T00:00:00Z",
          },
        ],
        created_at: "2026-12-19T00:00:00Z",
        updated_at: "2026-12-19T00:00:00Z",
      }),
      listProjects: vi.fn().mockResolvedValue({
        items: [{ id: "proj-1", title: "Demo Project", topic_tag: "editing", primary_language: "en" }],
        total: 1,
        limit: 100,
        offset: 0,
      }),
      getWeeklyReportMarkdown: vi.fn().mockResolvedValue("# ContentIQ Lab Weekly Review\n- Budget: 360 min"),
    },
  };
});

describe("Sprint 5 M2 Decision Loop UI", () => {
  it("promotes all four Sprint 5 workspaces in AppShell and keeps M3/M4 gated", () => {
    render(
      <AppShell>
        <div>Body</div>
      </AppShell>,
    );
    expect(screen.getByRole("link", { name: /Cohort Comparator/i })).toHaveAttribute("href", "/compare");
    expect(screen.getByRole("link", { name: /Experiments & Recs/i })).toHaveAttribute("href", "/experiments");
    expect(screen.getByRole("link", { name: /Weekly Planner/i })).toHaveAttribute("href", "/planner");
    expect(screen.getByRole("link", { name: /Portable Reports/i })).toHaveAttribute("href", "/reports");

    expect(screen.getByRole("button", { name: /Grounded Assistant/i })).toHaveAttribute("aria-disabled", "true");
    expect(screen.getByRole("button", { name: /Forecasting/i })).toHaveAttribute("aria-disabled", "true");
  });

  it("renders cohort comparator insufficient-cohort disclosure and excluded ledger", async () => {
    render(<CohortComparatorPage />);
    await waitFor(() => {
      expect(screen.getByText(/Insufficient Cohort/i)).toBeInTheDocument();
    });
    expect(screen.getByText("Different Age Clip")).toBeInTheDocument();
    expect(screen.getByText("missing_age_bucket")).toBeInTheDocument();
    expect(screen.getByText(/\+0\.50 percentage_points/)).toBeInTheDocument();
  });

  it("renders recommendations decision queue, locked plan, and staleness warning", async () => {
    render(<ExperimentsLabPage />);
    await waitFor(() => {
      expect(screen.getByText("Trim 650ms initial dead air")).toBeInTheDocument();
    });
    expect(screen.getByText(/Plan v1 Locked/i)).toBeInTheDocument();
    expect(screen.getByText(/STALE \(Re-evaluate\)/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Create Draft Experiment/i })).toBeInTheDocument();
  });

  it("renders weekly planner non-blocking overrun banner and task list", async () => {
    render(<WeeklyPlannerPage />);
    await waitFor(() => {
      expect(screen.getByText(/Excess: \+45 min over budget/i)).toBeInTheDocument();
    });
    expect(screen.getByText("YT Shorts Packaging")).toBeInTheDocument();
  });

  it("generates portable weekly markdown report preview", async () => {
    render(<PortableReportsPage />);
    fireEvent.click(screen.getByRole("button", { name: /Generate Report/i }));
    await waitFor(() => {
      expect(screen.getByText(/ContentIQ Lab Weekly Review/)).toBeInTheDocument();
    });
  });
});
