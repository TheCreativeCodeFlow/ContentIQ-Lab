import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import AnalyticsDashboardPage from "@/app/analytics/page";
import { PublicationsPanel } from "@/components/PublicationsPanel";
import {
  api,
  type AnalyticsSummaryResponse,
  type CsvValidationResponse,
  type EditVersion,
  type Publication,
  type PublicationDetail,
} from "@/lib/api";

vi.mock("next/navigation", () => ({
  usePathname: () => "/analytics",
}));

const sampleEdit: EditVersion = {
  id: "edit-1",
  project_id: "proj-1",
  version_number: 1,
  parent_edit_id: null,
  notes: "v1",
  original_filename: "sample.mp4",
  media_storage_mode: "reference_readonly",
  file_sha256: "abc123",
  file_size_bytes: 102400,
  media_format: "mp4",
  video_codec: "h264",
  audio_codec: "aac",
  duration_ms: 30000,
  width_px: 1080,
  height_px: 1920,
  fps: 30,
  logged_production_minutes: 120,
  logged_production_hours: 2.0,
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z",
};

const sampleSummary: AnalyticsSummaryResponse = {
  workspace: "personal",
  goal: "follower_growth",
  age_bucket_hours: 48,
  tolerance_hours: 12,
  date_from: null,
  date_to: null,
  effort_dedup_summary: {
    unique_edit_versions_published: 1,
    unique_production_hours: 2.0,
    platform_packaging_hours: 0.5,
    combined_attributed_followers: 28,
    combined_followers_per_unique_hour: 14.0,
    rule_note: "Cross-posting counts EditVersion production hours once.",
  },
  platforms: {
    youtube_shorts: {
      platform: "youtube_shorts",
      metric_regime_note: "yt_post_2025_03_31 (views vs engaged views distinct)",
      eligible_publications: 1,
      total_views: 1000,
      total_engaged_views: 820,
      total_reach: null,
      views_vs_engaged_views_distinct: true,
      kpis: [
        {
          key: "engagement_rate_by_views_pct",
          label: "Engagement Rate",
          value: 7.5,
          unit: "%",
          formula: "(likes+comments+shares)/views*100",
          method: "ratio",
          eligible_count: 1,
          numerator_total: 75,
          denominator_total: 1000,
          unavailable_reason: null,
        },
        {
          key: "avg_percentage_watched",
          label: "Avg % Watched",
          value: 120.0,
          unit: "%",
          formula: "avg_watch/duration*100",
          method: "ratio",
          eligible_count: 1,
          numerator_total: 36,
          denominator_total: 30,
          unavailable_reason: null,
        },
      ],
    },
    instagram_reels: {
      platform: "instagram_reels",
      metric_regime_note: "ig_unified_views_2025_04",
      eligible_publications: 1,
      total_views: 1200,
      total_engaged_views: null,
      total_reach: 950,
      views_vs_engaged_views_distinct: true,
      kpis: [
        {
          key: "engagement_rate_by_views_pct",
          label: "Engagement Rate",
          value: 6.5,
          unit: "%",
          formula: "(likes+comments+shares)/views*100",
          method: "ratio",
          eligible_count: 1,
          numerator_total: 78,
          denominator_total: 1200,
          unavailable_reason: null,
        },
      ],
    },
  },
  post_rows: [
    {
      publication_id: "pub-yt",
      edit_version_id: "edit-1",
      project_id: "proj-1",
      project_title: "Cross-Post Sample",
      edit_version_number: 1,
      platform: "youtube_shorts",
      account_label: "creator_yt",
      metric_regime: "yt_post_2025_03_31",
      published_at: "2026-12-01T10:00:00Z",
      published_date: "2026-12-01",
      post_age_hours: 48.0,
      age_bucket_hours: 48,
      snapshot_id: "snap-1",
      revision_number: 1,
      source: "manual",
      video_duration_sec: 30,
      logged_production_hours: 2.0,
      views: 1000,
      yt_engaged_views: 820,
      ig_reach: null,
      likes: 60,
      comments: 10,
      shares: 5,
      attributed_followers_gained: 12,
      avg_watch_duration_sec: 36.0,
      engagement_rate_by_views_pct: 7.5,
      follower_conversion_rate_pct: 1.2,
      avg_percentage_watched: 120.0,
      includes_replays_likely: true,
      share_rate_pct: 0.5,
      followers_per_production_hour: 6.0,
      null_reasons: {},
    },
  ],
  excluded_rows: [
    {
      publication_id: "pub-missing",
      project_id: "proj-2",
      project_title: "Pending 48h Snap",
      platform: "instagram_reels",
      account_label: "creator_ig",
      published_at: "2026-12-05T10:00:00Z",
      exclusion_reason: "missing_snapshot_for_age_bucket",
      detail: "No active snapshot recorded for 48h bucket.",
    },
  ],
  trend_series: {
    grouping_mode: "post_publication_date_fixed_age",
    x_axis_label: "Post Publication Date (UTC)",
    y_axis_note: "Distinct from daily account growth.",
    distinct_from_daily_account_growth: true,
    points: [
      {
        date: "2026-12-01",
        publication_id: "pub-yt",
        project_title: "Cross-Post Sample",
        platform: "youtube_shorts",
        views: 1000,
        engagement_rate_by_views_pct: 7.5,
        avg_percentage_watched: 120.0,
        attributed_followers_gained: 12,
      },
    ],
  },
};

const samplePub: Publication = {
  id: "pub-yt",
  edit_version_id: "edit-1",
  project_id: "proj-1",
  project_title: "Cross-Post Sample",
  edit_version_number: 1,
  platform: "youtube_shorts",
  account_label: "creator_yt",
  external_post_id: "yt_123",
  manual_identity_key: "ext:yt_123",
  permalink: null,
  published_at: "2026-12-01T10:00:00Z",
  published_timezone: "UTC",
  format_type: "short",
  source: "manual",
  status: "active",
  packaging_minutes: 15,
  metric_regime: "yt_post_2025_03_31",
  notes: null,
  is_demo: false,
  latest_active_snapshot: null,
  snapshot_count: 1,
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

describe("Sprint 4 Analytics Dashboard, CSV Importer, and PublicationsPanel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders separated platform KPIs, deduplicated production effort, replays badge, and dry-run CSV gating", async () => {
    vi.spyOn(api, "getAnalyticsSummary").mockResolvedValue(sampleSummary);
    vi.spyOn(api, "listImportBatches").mockResolvedValue([]);
    const badPreview: CsvValidationResponse = {
      validation_token: "tok-bad-1234567890",
      import_batch_id: "batch-bad",
      source_format: "canonical_csv",
      native_template_verified: true,
      file_sha256: "deadbeef1234",
      mapping_sha256: "map1234",
      detected_headers: ["edit_version_id", "views"],
      applied_mapping: { edit_version_id: "edit_version_id", views: "views" },
      missing_required_mappings: [],
      rows_total: 1,
      valid_count: 0,
      insert_count: 0,
      superseding_count: 0,
      duplicate_count: 0,
      rejected_count: 1,
      warnings: [],
      rows: [
        {
          row_number: 1,
          status: "rejected",
          publication_key: "youtube_shorts:primary:row-1",
          platform: "youtube_shorts",
          age_bucket_hours: null,
          errors: ["views: must be >= 0"],
          warnings: [],
          preview_values: {},
        },
      ],
      expires_at: "2026-12-05T00:00:00Z",
    };
    vi.spyOn(api, "validateCsvImport").mockResolvedValue(badPreview);

    render(<AnalyticsDashboardPage />);

    await waitFor(() => {
      expect(screen.getByTestId("unique-production-hours")).toHaveTextContent("2.00h");
    });

    expect(screen.getByTestId("combined-followers")).toHaveTextContent("28");
    expect(screen.getByTestId("combined-fph")).toHaveTextContent("14.00 /hr");
    expect(screen.getByTestId("platform-section-youtube_shorts")).toBeInTheDocument();
    expect(screen.getByTestId("platform-section-instagram_reels")).toBeInTheDocument();
    expect(screen.getByText(/Engaged Views: 820/)).toBeInTheDocument();
    expect(screen.getByText("Replays")).toBeInTheDocument();
    expect(screen.getByText("missing_snapshot_for_age_bucket")).toBeInTheDocument();

    // Test dry-run CSV with rejected rows disables commit button cleanly
    fireEvent.change(screen.getByTestId("csv-paste-textarea"), {
      target: { value: "edit_version_id,views\nedit-1,-10" },
    });
    fireEvent.click(screen.getByTestId("csv-validate-btn"));

    await waitFor(() => {
      expect(screen.getByTestId("csv-dry-run-preview")).toBeInTheDocument();
    });
    expect(screen.getByTestId("csv-commit-btn")).toBeDisabled();
    expect(screen.getByText("views: must be >= 0")).toBeInTheDocument();
  });

  it("renders PublicationsPanel and expands immutable snapshot history", async () => {
    vi.spyOn(api, "listPublications").mockResolvedValue([samplePub]);
    const detail: PublicationDetail = {
      ...samplePub,
      revisions: [
        {
          id: "rev-1",
          publication_id: "pub-yt",
          revision_number: 1,
          change_reason: "Initial creation",
          snapshot_json: {},
          created_at: "2026-12-01T10:00:00Z",
        },
      ],
      snapshots: [
        {
          id: "snap-1",
          publication_id: "pub-yt",
          import_batch_id: null,
          revision_number: 1,
          captured_at: "2026-12-03T10:00:00Z",
          imported_at: "2026-12-03T10:00:00Z",
          source: "manual",
          metric_regime: "yt_post_2025_03_31",
          post_age_hours: 48.0,
          age_bucket_hours: 48,
          units_json: null,
          correction_reason: null,
          row_payload_hash: "h1",
          is_active: false,
          supersedes_snapshot_id: null,
          views: 1000,
          likes: 60,
          comments: 10,
          shares: 5,
          attributed_followers_gained: 12,
          avg_watch_duration_sec: 18.0,
          ig_reach: null,
          ig_saved: null,
          ig_reels_skip_rate: null,
          yt_engaged_views: 820,
          yt_stayed_to_watch_pct: null,
          created_at: "2026-12-03T10:00:00Z",
        },
        {
          id: "snap-2",
          publication_id: "pub-yt",
          import_batch_id: null,
          revision_number: 2,
          captured_at: "2026-12-03T10:00:00Z",
          imported_at: "2026-12-03T10:05:00Z",
          source: "manual",
          metric_regime: "yt_post_2025_03_31",
          post_age_hours: 48.0,
          age_bucket_hours: 48,
          units_json: null,
          correction_reason: "Fixed like typo",
          row_payload_hash: "h2",
          is_active: true,
          supersedes_snapshot_id: "snap-1",
          views: 1000,
          likes: 70,
          comments: 10,
          shares: 5,
          attributed_followers_gained: 12,
          avg_watch_duration_sec: 18.0,
          ig_reach: null,
          ig_saved: null,
          ig_reels_skip_rate: null,
          yt_engaged_views: 820,
          yt_stayed_to_watch_pct: null,
          created_at: "2026-12-03T10:05:00Z",
        },
      ],
    };
    vi.spyOn(api, "getPublication").mockResolvedValue(detail);

    render(<PublicationsPanel edit={sampleEdit} />);

    await waitFor(() => {
      expect(screen.getByTestId("publication-card-youtube_shorts")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByTestId("manage-snapshots-pub-yt"));

    await waitFor(() => {
      expect(screen.getByTestId("snapshot-row-rev-1")).toBeInTheDocument();
      expect(screen.getByTestId("snapshot-row-rev-2")).toBeInTheDocument();
    });
    expect(screen.getByText("Superseded")).toBeInTheDocument();
    expect(screen.getByText("Active")).toBeInTheDocument();
    expect(screen.getByText("Fixed like typo")).toBeInTheDocument();
  });

  it("handles empty platform metrics (total_views: null, total_reach omitted) cleanly", async () => {
    const partialSummary: AnalyticsSummaryResponse = {
      ...sampleSummary,
      platforms: {
        ...sampleSummary.platforms,
        instagram_reels: {
          platform: "instagram_reels",
          metric_regime_note: "ig_unified_views_2025_04",
          eligible_publications: 0,
          total_views: null,
          total_engaged_views: null,
          kpis: [],
        },
      },
    };
    vi.spyOn(api, "getAnalyticsSummary").mockResolvedValue(partialSummary);
    vi.spyOn(api, "listImportBatches").mockResolvedValue([]);

    render(<AnalyticsDashboardPage />);

    await waitFor(() => {
      expect(screen.getByTestId("platform-section-instagram_reels")).toBeInTheDocument();
    });
    expect(screen.getByText(/No eligible Instagram Reels publications/)).toBeInTheDocument();
  });
});
