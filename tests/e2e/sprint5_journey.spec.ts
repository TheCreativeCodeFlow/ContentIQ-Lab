import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import fs from "node:fs";
import path from "node:path";

const REPO_ROOT = path.resolve(__dirname, "../..");
const SCREENSHOT_DIR = path.join(REPO_ROOT, "docs/evidence/checks/sprint-05/screenshots");
const EVIDENCE_JSON = path.join(
  REPO_ROOT,
  "docs/evidence/checks/sprint-05/EVD-006-e2e-summary.json",
);
const API_BASE = "http://127.0.0.1:8000/api/v1";

interface CreatedProject {
  id: string;
  slug: string;
  editId: string;
  pubId: string;
}

async function seedPost(opts: {
  title: string;
  platform?: "youtube_shorts" | "instagram_reels";
  views: number;
  followers: number;
  ageHours?: number;
}): Promise<CreatedProject> {
  const plat = opts.platform ?? "youtube_shorts";
  const ageH = opts.ageHours ?? 24;
  const projRes = await fetch(`${API_BASE}/projects`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title: opts.title,
      topic_tag: "editing",
      primary_language: "en",
      is_demo: false,
    }),
  });
  expect(projRes.ok).toBeTruthy();
  const proj = await projRes.json();

  const detail = await (await fetch(`${API_BASE}/projects/${proj.id}`)).json();
  const editId: string = detail.edits[0].id;

  const pubAt = new Date("2026-12-10T12:00:00Z");
  const capAt = new Date(pubAt.getTime() + ageH * 3600 * 1000);
  const pubRes = await fetch(`${API_BASE}/publications`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      edit_version_id: editId,
      platform: plat,
      account_label: plat === "youtube_shorts" ? "yt_main" : "ig_main",
      published_at: pubAt.toISOString(),
      packaging_minutes: 15,
    }),
  });
  expect(pubRes.ok).toBeTruthy();
  const pub = await pubRes.json();

  const snapRes = await fetch(`${API_BASE}/publications/${pub.id}/snapshots`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      captured_at: capAt.toISOString(),
      post_age_hours: ageH,
      age_bucket_hours: ageH,
      views: opts.views,
      likes: Math.round(opts.views * 0.05),
      comments: 5,
      shares: 2,
      attributed_followers_gained: opts.followers,
      source: "manual",
    }),
  });
  expect(snapRes.ok).toBeTruthy();
  return { id: proj.id, slug: proj.slug, editId, pubId: pub.id };
}

test.describe("ContentIQ Lab Sprint 5 M2 End-to-End Decision Loop & Accessibility", () => {
  const createdProjects: CreatedProject[] = [];

  test.beforeAll(async () => {
    fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
    createdProjects.push(
      await seedPost({ title: "S5 Base Short 1", views: 1000, followers: 10 }),
      await seedPost({ title: "S5 Base Short 2", views: 1000, followers: 11 }),
      await seedPost({ title: "S5 Base Short 3", views: 1000, followers: 12 }),
      await seedPost({ title: "S5 Focal Short", views: 1000, followers: 8 }),
      await seedPost({ title: "S5 Revised Short", views: 1000, followers: 22 }),
      await seedPost({
        title: "S5 Cross-Platform IG Excluded",
        platform: "instagram_reels",
        views: 1500,
        followers: 18,
      }),
    );
  });

  test.afterAll(async () => {
    for (const p of createdProjects) {
      await fetch(`${API_BASE}/projects/${p.id}`, {
        method: "DELETE",
        headers: { "X-Confirm-Delete": `DELETE ${p.slug}` },
      });
    }
    const planRes = await fetch(
      `${API_BASE}/planner/tasks?week_start_date=2026-12-14&workspace=personal&timezone=UTC`,
    );
    if (planRes.ok) {
      const plan = await planRes.json();
      for (const t of plan.tasks ?? []) {
        await fetch(`${API_BASE}/planner/tasks/${t.id}`, { method: "DELETE" });
      }
    }
  });

  test("complete cohort comparison -> rec decision -> locked experiment -> planner budget -> portable reports + Axe", async ({
    page,
  }) => {
    // 1. Cohort Comparator (/compare)
    await page.goto("/compare");
    await expect(page.getByRole("heading", { name: "Same-Age Cohort Comparator" })).toBeVisible();

    const focalSelect = page.getByLabel("Focal Publication");
    await expect(focalSelect).toBeVisible();
    const focalPub = createdProjects[3];
    await focalSelect.selectOption(focalPub.pubId);
    await page.getByLabel("Comparison Title (optional)").fill("Sprint 5 E2E 24h Cohort Audit");
    await page.getByRole("button", { name: "Run Cohort Comparison" }).click();

    await expect(page.getByText("Cohort Size Valid (N >= 3)")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText("Included Posts")).toBeVisible();
    await expect(page.getByText("Excluded Ledger")).toBeVisible();
    await expect(page.getByText("S5 Cross-Platform IG Excluded")).toBeVisible();

    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "01-cohort-comparator.png"),
      fullPage: true,
    });
    const axeCompare = await new AxeBuilder({ page }).analyze();
    expect(axeCompare.violations).toEqual([]);

    // 2. Generate Rule Recommendation -> lands on /experiments
    await page.getByRole("button", { name: /Generate Rule Recommendation/i }).click();
    await expect(page).toHaveURL(/\/experiments/);
    await expect(
      page.getByRole("heading", { name: /Recommendations & Experiment Lab/i }),
    ).toBeVisible();

    await page.getByRole("button", { name: "Accept" }).first().click();
    await expect(page.getByText(/Recorded decision 'accepted'/i)).toBeVisible();

    // Update numeric minimum evidence to 1 so our revised short evaluates to SUPPORTED,
    // and set baseline manually to 1.0% for exact deterministic check
    await page.getByLabel("Min Evidence Posts").fill("1");
    await page.getByLabel("Manual Baseline (opt)").fill("1.0");
    await page.getByRole("button", { name: "Create Draft Experiment" }).click();
    await expect(page.getByText(/Created experiment/i)).toBeVisible();

    await page.getByRole("button", { name: /Launch & Lock Plan/i }).first().click();
    await expect(page.getByText(/Plan v1 Locked/i).first()).toBeVisible();

    const revLabel = page.locator("label", { hasText: "S5 Revised Short (youtube_shorts)" }).first();
    await revLabel.locator("input[type='checkbox']").check();
    await page.getByRole("button", { name: "Save & Evaluate" }).first().click();
    await expect(page.getByText(/Outcome v1: SUPPORTED/i).first()).toBeVisible({ timeout: 10_000 });

    // Also verify cold-start manual experiment without prior recommendation
    await page.getByLabel("Experiment Title").fill("Cold-Start Direct Outcome Hypothesis");
    await page
      .getByLabel("Locked Hypothesis Statement")
      .fill("Direct outcome framing increases 24h conversion even with zero prior history.");
    await page.getByLabel("Intended Single Edit Change").fill("Start at frame 1 with result.");
    await page.getByRole("button", { name: "Create Draft Experiment" }).click();
    await expect(
      page.getByRole("heading", { name: "Cold-Start Direct Outcome Hypothesis" }),
    ).toBeVisible();

    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "02-experiments-lab.png"),
      fullPage: true,
    });
    const axeExperiments = await new AxeBuilder({ page }).analyze();
    expect(axeExperiments.violations).toEqual([]);

    // 3. Weekly 6-Hour Planner (/planner): 150 + 60 + 120 + 30 = 360 -> +45m = 45m excess
    await page.goto("/planner");
    await page.getByLabel("Week Start").fill("2026-12-14");
    await expect(page.getByText("0m / 360m")).toBeVisible();

    const addTask = async (title: string, type: string, mins: string) => {
      await page.getByLabel("Task Title").fill(title);
      await page.getByLabel("Task Type").selectOption(type);
      await page.getByLabel("Est. Minutes & Prio").fill(mins);
      await page.locator("form button[type='submit']").last().click();
      await expect(page.getByText(title).first()).toBeVisible({ timeout: 10_000 });
    };

    await addTask("Demo Reel Edit", "production", "150");
    await addTask("Placement Story", "production", "60");
    await addTask("Tutorial Cut", "production", "120");
    await addTask("Cohort & Experiment Review", "review", "30");
    await expect(page.getByText("Remaining: 0 min")).toBeVisible();

    await addTask("YT Thumbnail Packaging", "packaging", "45");
    await expect(page.getByText("Excess: +45 min over budget")).toBeVisible();
    await expect(page.getByText(/Overrun warning:/i)).toBeVisible();

    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "03-weekly-planner.png"),
      fullPage: true,
    });
    const axePlanner = await new AxeBuilder({ page }).analyze();
    expect(axePlanner.violations).toEqual([]);

    // 4. Portable Reports (/reports)
    await page.goto("/reports");
    await page.getByLabel("Week Start & TZ").fill("2026-12-14");
    await page.getByRole("button", { name: "Generate Report" }).click();
    await expect(page.locator("pre")).toContainText("ContentIQ Lab Weekly Review (2026-12-14");
    await expect(page.locator("pre")).toContainText("Outbound Network Calls:** `0`");

    await page.getByLabel("Export Format").selectOption("json");
    await page.getByRole("button", { name: "Generate Report" }).click();
    await expect(page.locator("pre")).toContainText('"outbound_network_calls": 0');

    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "04-portable-reports.png"),
      fullPage: true,
    });
    const axeReports = await new AxeBuilder({ page }).analyze();
    expect(axeReports.violations).toEqual([]);

    // Persist Sprint 5 E2E + Axe evidence JSON
    fs.writeFileSync(
      EVIDENCE_JSON,
      JSON.stringify(
        {
          evidence_id: "EVD-006",
          executed_at: new Date().toISOString(),
          routes_audited: ["/compare", "/experiments", "/planner", "/reports"],
          axe_violations: {
            compare: axeCompare.violations.length,
            experiments: axeExperiments.violations.length,
            planner: axePlanner.violations.length,
            reports: axeReports.violations.length,
          },
          screenshots: [
            "docs/evidence/checks/sprint-05/screenshots/01-cohort-comparator.png",
            "docs/evidence/checks/sprint-05/screenshots/02-experiments-lab.png",
            "docs/evidence/checks/sprint-05/screenshots/03-weekly-planner.png",
            "docs/evidence/checks/sprint-05/screenshots/04-portable-reports.png",
          ],
          status: "PASSED",
        },
        null,
        2,
      ) + "\n",
    );
  });
});
