import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { execFileSync, spawn } from "node:child_process";

const REPO_ROOT = path.resolve(__dirname, "../..");
const SCREENSHOT_DIR = path.join(REPO_ROOT, "docs/evidence/checks/sprint-01/screenshots");
const API_DIR = path.join(REPO_ROOT, "apps/api");
const API_BASE = "http://127.0.0.1:8000/api/v1";

function getStaticFfmpeg(): string {
  const out = execFileSync(
    path.join(API_DIR, ".venv/bin/python"),
    ["-c", "import static_ffmpeg.run as r; print(r.get_or_fetch_platform_executables_else_raise()[0])"],
    { encoding: "utf-8" },
  ).trim();
  return out;
}

function sha256File(filePath: string): string {
  return crypto.createHash("sha256").update(fs.readFileSync(filePath)).digest("hex");
}

test.describe("ContentIQ Lab Sprint 1 Full E2E Journey & Accessibility", () => {
  let fixtureVideoPath: string;
  let origSha256: string;
  let origMtimeMs: number;

  test.beforeAll(() => {
    fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
    const fixtureDir = path.join(REPO_ROOT, "tests/.tmp_fixtures");
    fs.mkdirSync(fixtureDir, { recursive: true });
    fixtureVideoPath = path.join(fixtureDir, "e2e_davinci_reel.mp4");
    const ffmpeg = getStaticFfmpeg();
    execFileSync(ffmpeg, [
      "-y",
      "-f",
      "lavfi",
      "-i",
      "testsrc=duration=3.0:size=720x1280:rate=30",
      "-f",
      "lavfi",
      "-i",
      "sine=frequency=440:duration=3.0",
      "-c:v",
      "libx264",
      "-pix_fmt",
      "yuv420p",
      "-c:a",
      "aac",
      fixtureVideoPath,
    ]);
    origSha256 = sha256File(fixtureVideoPath);
    origMtimeMs = fs.statSync(fixtureVideoPath).mtimeMs;
  });

  test("complete 13-step creator workflow, persistence across backend restart, a11y, and media integrity", async ({
    page,
  }) => {
    // 1. Verify initial Overview empty state & accessibility
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
    await expect(page.getByTestId("overview-projects-count")).toHaveText("0");
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "01-overview-empty.png"), fullPage: true });

    const overviewAxe = await new AxeBuilder({ page }).analyze();
    expect(overviewAxe.violations).toEqual([]);

    // 2. Update Creator Profile
    await page.goto("/profile");
    await page.getByLabel("Creator Display Name").fill("Rahul BTech Creator");
    await page.getByLabel("Weekly Production Time Budget (hours)").fill("6.0");
    await page.getByRole("button", { name: "Save Profile" }).click();
    await expect(page.getByText("Creator profile saved to PostgreSQL.")).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "02-creator-profile.png"), fullPage: true });

    // 3. Create a Content Project in Content Library
    await page.goto("/library");
    await page.getByLabel("Project Title").fill("Sprint 1 E2E RAG Demo");
    await page.getByLabel("Topic Tag").fill("ai_project_demo");
    await page.getByLabel("Language").selectOption("hinglish");
    await page.getByLabel("Description / Goal Note (optional)").fill("Initial Sprint 1 hook test");
    await page.getByRole("button", { name: "Create" }).click();
    await expect(page.getByText("Sprint 1 E2E RAG Demo")).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "03-content-library.png"), fullPage: true });

    await page.getByRole("link", { name: /Open/ }).first().click();
    await expect(page).toHaveURL(/\/projects\/[0-9a-f-]+$/);
    await expect(page.getByRole("heading", { name: "Sprint 1 E2E RAG Demo" })).toBeVisible();
    const projectUrl = page.url();

    // 4. Import synthetic video via Local Disk Path (reference_readonly)
    await page.getByRole("button", { name: "Local Disk Path" }).click();
    await page.getByLabel("Absolute local file path (.mp4 or .mov)").fill(fixtureVideoPath);
    await page.getByRole("button", { name: "Ingest & Inspect Metadata" }).click();

    // 5. Inspect video metadata (SHA-256, resolution, codecs)
    await expect(page.getByTestId("media-sha256")).toHaveText(origSha256);
    await expect(page.getByText("720×1280")).toBeVisible();
    await expect(page.getByText(/h264 \/ aac/)).toBeVisible();

    // 6. Play and seek through the video
    const videoEl = page.locator("video");
    await expect(videoEl).toBeVisible();
    await page.getByLabel("Seek (s)").fill("1.5");
    await page.getByRole("button", { name: "Jump" }).click();
    await expect
      .poll(async () => videoEl.evaluate((v: HTMLVideoElement) => v.currentTime))
      .toBeGreaterThanOrEqual(1.4);
    await page.getByRole("button", { name: "Play / Pause" }).click();
    await page.waitForTimeout(400);
    await page.getByRole("button", { name: "Play / Pause" }).click();

    // 7. Record production time (45m editing)
    await page.getByLabel("Activity").selectOption("editing");
    await page.getByLabel("Minutes").fill("45");
    await page.getByLabel("Notes (optional)").fill("DaVinci vertical cut");
    await page.getByRole("button", { name: "Log" }).click();
    await expect(page.getByTestId("edit-total-hours")).toContainText("45 min (0.75 hrs)");

    // 8. Update the project metadata
    await page.getByLabel("Title").fill("Sprint 1 E2E RAG Demo Revised");
    await page.getByRole("button", { name: "Save" }).click();
    await expect(page.getByText("Project details saved.")).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "04-project-detail-media-time.png"), fullPage: true });

    const projectAxe = await new AxeBuilder({ page }).analyze();
    expect(projectAxe.violations).toEqual([]);

    // 9. Refresh the application and check Overview & Time Tracker
    await page.reload();
    await expect(page.getByRole("heading", { name: "Sprint 1 E2E RAG Demo Revised" })).toBeVisible();
    await expect(page.getByTestId("media-sha256")).toHaveText(origSha256);
    await expect(page.getByTestId("edit-total-hours")).toContainText("45 min (0.75 hrs)");

    await page.goto("/");
    await expect(page.getByTestId("overview-projects-count")).toHaveText("1");
    await expect(page.getByTestId("overview-videos-count")).toHaveText("1");
    await expect(page.getByTestId("overview-hours-count")).toHaveText("0.75h");
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "05-overview-populated.png"), fullPage: true });

    await page.goto("/time-tracker");
    await expect(page.getByRole("heading", { name: "Production Time Tracker" })).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "06-time-tracker.png"), fullPage: true });

    await page.goto("/settings");
    await expect(page.getByText("connected")).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "07-settings-health.png"), fullPage: true });

    const settingsAxe = await new AxeBuilder({ page }).analyze();
    expect(settingsAxe.violations).toEqual([]);

    // 10 & 11. Restart backend API server and verify data persistence in PostgreSQL
    const pidFile = path.join(REPO_ROOT, "data/logs/api.pid");
    let killedPid = false;
    try {
      const activePidStr = execFileSync("lsof", ["-tiTCP:8000", "-sTCP:LISTEN"], {
        encoding: "utf-8",
      }).trim();
      for (const p of activePidStr.split(/\s+/).filter(Boolean)) {
        const pidNum = Number.parseInt(p, 10);
        if (Number.isFinite(pidNum)) {
          process.kill(pidNum, "SIGTERM");
          killedPid = true;
        }
      }
    } catch {
      // No listener found on 8000
    }
    if (killedPid) {
      await page.waitForTimeout(800);
    }
    const uvicornBin = path.join(API_DIR, ".venv/bin/uvicorn");
    const outLog = fs.openSync(path.join(REPO_ROOT, "data/logs/api_stdout.log"), "a");
    const child = spawn(
      uvicornBin,
      ["app.main:app", "--host", "127.0.0.1", "--port", "8000"],
      { cwd: API_DIR, detached: true, stdio: ["ignore", outLog, outLog] },
    );
    child.unref();
    fs.writeFileSync(pidFile, String(child.pid));

    await expect
      .poll(async () => {
        try {
          const r = await fetch(`${API_BASE}/health`);
          return r.ok;
        } catch {
          return false;
        }
      })
      .toBe(true);

    await page.goto(projectUrl);
    await expect(page.getByRole("heading", { name: "Sprint 1 E2E RAG Demo Revised" })).toBeVisible();
    await expect(page.getByTestId("media-sha256")).toHaveText(origSha256);
    await expect(page.getByTestId("edit-total-hours")).toContainText("45 min (0.75 hrs)");

    // 12. Delete the test project via native <dialog> confirmation
    await page.getByRole("button", { name: "Delete Project" }).click();
    const confirmInput = page.getByLabel(/Type DELETE .* to confirm/);
    await expect(confirmInput).toBeVisible();
    const placeholderSlug = (await confirmInput.getAttribute("placeholder")) ?? "";
    await confirmInput.fill(placeholderSlug);
    await page.getByRole("button", { name: "Confirm Delete" }).click();
    await expect(page).toHaveURL(/\/library$/);
    await expect(page.getByText("Sprint 1 E2E RAG Demo Revised")).toHaveCount(0);

    // 13. Verify original media integrity (SHA-256 & mtime unchanged)
    expect(fs.existsSync(fixtureVideoPath)).toBe(true);
    expect(sha256File(fixtureVideoPath)).toBe(origSha256);
    expect(fs.statSync(fixtureVideoPath).mtimeMs).toBe(origMtimeMs);
  });
});
