import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";

const REPO_ROOT = path.resolve(__dirname, "../..");
const SCREENSHOT_DIR = path.join(REPO_ROOT, "docs/evidence/checks/sprint-04/screenshots");
const EVIDENCE_JSON = path.join(
  REPO_ROOT,
  "docs/evidence/checks/sprint-04/EVD-006-e2e-summary.json",
);
const API_DIR = path.join(REPO_ROOT, "apps/api");
const API_BASE = "http://127.0.0.1:8000/api/v1";

function getStaticFfmpeg(): string {
  return execFileSync(
    path.join(API_DIR, ".venv/bin/python"),
    ["-c", "import static_ffmpeg.run as r; print(r.get_or_fetch_platform_executables_else_raise()[0])"],
    { encoding: "utf-8" },
  ).trim();
}

function sha256File(filePath: string): string {
  return crypto.createHash("sha256").update(fs.readFileSync(filePath)).digest("hex");
}

function makeSynthetic30sMp4(ff: string, outPath: string): void {
  execFileSync(ff, [
    "-y",
    "-hide_banner",
    "-loglevel",
    "error",
    "-f",
    "lavfi",
    "-i",
    "color=c=0x0f172a:s=1080x1920:r=24:d=30",
    "-f",
    "lavfi",
    "-i",
    "sine=frequency=440:sample_rate=44100:duration=30",
    "-c:v",
    "libx264",
    "-preset",
    "ultrafast",
    "-pix_fmt",
    "yuv420p",
    "-c:a",
    "aac",
    outPath,
  ]);
}

test.describe("ContentIQ Lab Sprint 4 Publications, CSV Dry-Run, & Analytics E2E", () => {
  let sampleVideoPath: string;
  let origSha256: string;
  let origMtimeMs: number;

  test.beforeAll(() => {
    fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
    const fixtureDir = path.join(REPO_ROOT, "tests/.tmp_fixtures_s4");
    fs.mkdirSync(fixtureDir, { recursive: true });
    const ff = getStaticFfmpeg();
    sampleVideoPath = path.join(fixtureDir, "e2e_sprint4_30s.mp4");
    makeSynthetic30sMp4(ff, sampleVideoPath);
    origSha256 = sha256File(sampleVideoPath);
    origMtimeMs = fs.statSync(sampleVideoPath).mtimeMs;
  });

  test("complete publication, manual snapshot correction, CSV dry-run/commit, analytics filters, and accessibility journey", async ({
    page,
  }) => {
    // 1. Create Project via Content Library
    await page.goto("/library");
    await page.getByLabel("Project Title").fill("Sprint 4 Analytics Journey");
    await page.getByLabel("Topic Tag").fill("workflow");
    await page.getByRole("button", { name: "Create" }).click();
    await expect(page.getByText("Sprint 4 Analytics Journey")).toBeVisible();

    await page.getByRole("link", { name: /Open/ }).first().click();
    await expect(page).toHaveURL(/\/projects\/[0-9a-f-]+$/);
    const projectUrl = page.url();

    // 2. Import 30s synthetic MP4 via reference_readonly path
    await page.getByRole("button", { name: "Local Disk Path" }).click();
    await page.getByLabel("Absolute local file path (.mp4 or .mov)").fill(sampleVideoPath);
    await page.getByRole("button", { name: "Ingest & Inspect Metadata" }).click();
    await expect(page.getByText(/30\.0s/).first()).toBeVisible({ timeout: 15_000 });

    // Extract active edit_version_id cleanly from video src
    const videoSrc = await page.locator("video").getAttribute("src");
    const editId = videoSrc?.split("/edits/")[1]?.split("/")[0] ?? "";
    expect(editId).toMatch(/^[0-9a-f-]{36}$/);

    // Log 120 minutes (2.00 hours) production time on Edit v1
    await page.getByLabel("Minutes").fill("120");
    await page.getByLabel("Notes (optional)").fill("Sprint 4 production effort");
    await page.getByRole("button", { name: "Log", exact: true }).click();
    await expect(page.getByText(/2\.00h/).first()).toBeVisible({ timeout: 10_000 });

    // 3. Create Manual YouTube Shorts Publication (no external_post_id -> unique manual identity)
    await page.getByTestId("toggle-create-publication").click();
    await page.getByLabel("Platform", { exact: true }).selectOption("youtube_shorts");
    await page.getByLabel("Account Label", { exact: true }).fill("creator_yt_s4");
    await page.getByLabel("Published At (ISO 8601 UTC)", { exact: true }).fill("2026-12-01T10:00:00Z");
    await page.getByLabel("Published Timezone (IANA)", { exact: true }).fill("UTC");
    await page.getByLabel("Platform Packaging Mins", { exact: true }).fill("15");
    await page.getByTestId("submit-create-publication").click();

    await expect(page.getByTestId("publication-card-youtube_shorts")).toBeVisible({ timeout: 10_000 });

    // Add 48h manual snapshot (views=1000, likes=60, comments=10, shares=5, followers=12, watch=18.0, yt_engaged=820)
    await page.getByLabel("Views", { exact: true }).fill("1000");
    await page.getByLabel("Likes", { exact: true }).fill("60");
    await page.getByLabel("Comments", { exact: true }).fill("10");
    await page.getByLabel("Shares", { exact: true }).fill("5");
    await page.getByLabel("Followers Gained", { exact: true }).fill("12");
    await page.getByLabel("Avg Watch Duration (sec)", { exact: true }).fill("18.0");
    await page.getByLabel("YT Engaged Views (optional)", { exact: true }).fill("820");
    await page.locator('[data-testid^="save-snapshot-"]').click();

    await expect(page.getByTestId("snapshot-row-rev-1")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByTestId("snapshot-row-rev-1")).toContainText("1000");

    // 4. Open /analytics Performance & Imports Dashboard
    await page.goto("/analytics");
    await expect(page.getByTestId("unique-production-hours")).toHaveText("2.00h", { timeout: 10_000 });
    await expect(page.getByTestId("kpi-youtube_shorts-engagement_rate_by_views_pct")).toContainText(
      "7.50%",
    );
    await expect(page.getByTestId("kpi-youtube_shorts-follower_conversion_rate_pct")).toContainText(
      "1.20%",
    );
    await expect(page.getByTestId("kpi-youtube_shorts-avg_percentage_watched")).toContainText("60.00%");
    await expect(page.getByText(/Engaged Views: 820/)).toBeVisible();

    // 5. Dry-Run Invalid CSV -> Confirm Disabled & Zero Writes
    const badCsv = [
      "edit_version_id,platform,published_at,captured_at,age_bucket_hours,views,likes,comments,shares",
      `${editId},youtube_shorts,05/06/2026,2026-12-03T10:00:00Z,37,-50,5,=CMD(),1`,
    ].join("\n");
    await page.getByTestId("csv-paste-textarea").fill(badCsv);
    await page.getByTestId("csv-validate-btn").click();
    await expect(page.getByTestId("csv-dry-run-preview")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByTestId("csv-dry-run-preview")).toContainText("Rejected: 1");
    await expect(page.getByTestId("csv-commit-btn")).toBeDisabled();

    // 6. Dry-Run & Commit Valid Cross-Posted Instagram Reels CSV (36s watch on 30s video -> 120.0% Replays)
    const validCsv = [
      "edit_version_id,platform,account_label,external_post_id,published_at,captured_at,age_bucket_hours,views,likes,comments,shares,attributed_followers_gained,avg_watch_duration_sec,packaging_minutes,ig_reach",
      `${editId},instagram_reels,creator_ig_s4,ig_e2e_post_1,2026-12-01T11:00:00Z,2026-12-03T11:00:00Z,48,1000,70,10,5,16,36.0,15,920`,
    ].join("\n");
    await page.getByTestId("csv-paste-textarea").fill(validCsv);
    await page.getByTestId("csv-validate-btn").click();
    await expect(page.getByTestId("csv-dry-run-preview")).toContainText("Inserts: 1");
    await expect(page.getByTestId("csv-dry-run-preview")).toContainText("Rejected: 0");
    await expect(page.getByTestId("csv-commit-btn")).toBeEnabled();
    await page.getByTestId("csv-commit-btn").click();

    await expect(page.getByTestId("csv-commit-receipt")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByTestId("csv-commit-receipt")).toContainText("Publications created: 1");
    await expect(page.getByTestId("csv-commit-receipt")).toContainText("Inserted: 1");
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "03-csv-commit-receipt.png"),
      fullPage: false,
    });

    // Repeat identical CSV validation -> Duplicates: 1, Inserts: 0 (0 duplicates created)
    await page.getByTestId("csv-validate-btn").click();
    await expect(page.getByTestId("csv-dry-run-preview")).toContainText("Duplicates: 1");
    await expect(page.getByTestId("csv-dry-run-preview")).toContainText("Inserts: 0");

    // Verify cross-post non-double-counted effort (STILL 2.00h, combined followers 28, 14.00 /hr!)
    await expect(page.getByTestId("unique-production-hours")).toHaveText("2.00h");
    await expect(page.getByTestId("combined-followers")).toHaveText("28");
    await expect(page.getByTestId("combined-fph")).toHaveText("14.00 /hr");
    await expect(page.getByText("Replays", { exact: true })).toBeVisible();
    await expect(page.getByText(/IG Reach: 920/)).toBeVisible();

    // 7. Age Bucket Filter (24h excludes 48h explicitly)
    await page.getByTestId("filter-age-bucket").selectOption("24");
    await expect(page.getByText(/Excluded Publications \(2\)/)).toBeVisible({ timeout: 10_000 });
    await page.getByTestId("filter-age-bucket").selectOption("48");
    await expect(page.getByTestId("combined-followers")).toHaveText("28", { timeout: 10_000 });

    // Capture full dashboard screenshot & run Axe accessibility check on /analytics
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "02-analytics-dashboard-overview.png"),
      fullPage: true,
    });
    const axeAnalytics = await new AxeBuilder({ page }).analyze();
    expect(axeAnalytics.violations).toEqual([]);

    // 8. Drill-down link back to Project Studio & correct YouTube snapshot likes 60 -> 70
    await page
      .locator("table")
      .first()
      .getByRole("link", { name: /Sprint 4 Analytics Journey/ })
      .first()
      .click();
    await expect(page).toHaveURL(/\/projects\/.+#publications-panel/);

    await page
      .getByTestId("publication-card-youtube_shorts")
      .locator('[data-testid^="manage-snapshots-"]')
      .click();
    await page.getByLabel("Likes", { exact: true }).fill("70");
    await page.getByLabel("Correction Reason (if updating)", { exact: true }).fill("Corrected like count");
    await page.locator('[data-testid^="save-snapshot-"]').click();

    await expect(page.getByTestId("snapshot-row-rev-2")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByTestId("snapshot-row-rev-2")).toContainText("Active");
    await expect(page.getByTestId("snapshot-row-rev-1")).toContainText("Superseded");

    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "01-project-publications-snapshots.png"),
      fullPage: true,
    });
    const axeProject = await new AxeBuilder({ page }).analyze();
    expect(axeProject.violations).toEqual([]);

    // 9. Return to /analytics & reload page -> verify updated YT ER (8.50%) persisted in DB
    await page.goto("/analytics");
    await page.reload();
    await expect(page.getByTestId("kpi-youtube_shorts-engagement_rate_by_views_pct")).toContainText(
      "8.50%",
      { timeout: 10_000 },
    );

    // Save E2E + Axe evidence JSON
    const summaryApi = await (await fetch(`${API_BASE}/analytics/summary?workspace=personal&age_bucket_hours=48`)).json();
    fs.writeFileSync(
      EVIDENCE_JSON,
      JSON.stringify(
        {
          evidence_id: "EVD-006",
          executed_at: new Date().toISOString(),
          analytics_axe_violations: axeAnalytics.violations.length,
          project_axe_violations: axeProject.violations.length,
          persisted_unique_production_hours: summaryApi.effort_dedup_summary.unique_production_hours,
          persisted_combined_followers: summaryApi.effort_dedup_summary.combined_attributed_followers,
          persisted_combined_fph: summaryApi.effort_dedup_summary.combined_followers_per_unique_hour,
          original_sha256_preserved: sha256File(sampleVideoPath) === origSha256,
        },
        null,
        2,
      ) + "\n",
    );

    // 10. Clean Project Delete & verify original video integrity
    await page.goto(projectUrl);
    await page.getByRole("button", { name: "Delete Project" }).click();
    const confirmInput = page.getByLabel(/Type DELETE .* to confirm/);
    await expect(confirmInput).toBeVisible();
    await expect(page.getByText(/Publications: 2/)).toBeVisible();
    const expectedPhrase = (await confirmInput.getAttribute("placeholder")) ?? "";
    await confirmInput.fill(expectedPhrase);
    await page.getByRole("button", { name: "Confirm Delete" }).click();
    await expect(page).toHaveURL(/\/library$/);

    expect(sha256File(sampleVideoPath)).toBe(origSha256);
    expect(fs.statSync(sampleVideoPath).mtimeMs).toBe(origMtimeMs);
  });
});
