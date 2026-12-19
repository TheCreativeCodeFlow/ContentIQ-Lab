import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { execFileSync, spawn } from "node:child_process";

const REPO_ROOT = path.resolve(__dirname, "../..");
const SCREENSHOT_DIR = path.join(REPO_ROOT, "docs/evidence/checks/sprint-02/screenshots");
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

test.describe("ContentIQ Lab Sprint 2 Technical Analysis & Timeline E2E", () => {
  let sampleVideoPath: string;
  let longCancelVideoPath: string;
  let origSha256: string;
  let origMtimeMs: number;

  test.beforeAll(() => {
    fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
    const fixtureDir = path.join(REPO_ROOT, "tests/.tmp_fixtures");
    fs.mkdirSync(fixtureDir, { recursive: true });
    const ff = getStaticFfmpeg();

    // Rich clip: [0-1.5s black+silent], [1.5-3.0s testsrc+440Hz], [3.0-4.5s blue+660Hz]
    sampleVideoPath = path.join(fixtureDir, "e2e_sprint2_sample.mp4");
    execFileSync(ff, [
      "-y",
      "-hide_banner",
      "-loglevel",
      "error",
      "-f", "lavfi", "-i", "color=c=black:s=720x1280:r=30:d=1.5",
      "-f", "lavfi", "-i", "testsrc2=s=720x1280:r=30:d=1.5",
      "-f", "lavfi", "-i", "color=c=blue:s=720x1280:r=30:d=1.5",
      "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=1.5",
      "-f", "lavfi", "-i", "sine=f=440:r=48000:d=1.5",
      "-f", "lavfi", "-i", "sine=f=660:r=48000:d=1.5",
      "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v];[3:a][4:a][5:a]concat=n=3:v=0:a=1[a]",
      "-map", "[v]", "-map", "[a]",
      "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac",
      sampleVideoPath,
    ]);
    origSha256 = sha256File(sampleVideoPath);
    origMtimeMs = fs.statSync(sampleVideoPath).mtimeMs;

    // Longer 45s 1080p clip for deterministic mid-run cancellation in UI
    longCancelVideoPath = path.join(fixtureDir, "e2e_sprint2_long_cancel.mp4");
    execFileSync(ff, [
      "-y",
      "-hide_banner",
      "-loglevel",
      "error",
      "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=45.0",
      "-f", "lavfi", "-i", "sine=f=440:r=48000:d=45.0",
      "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac",
      longCancelVideoPath,
    ]);
  });

  test("16-step Sprint 2 workflow: analysis, timeline, seeking, filters, cancel, restart persistence, a11y", async ({
    page,
  }) => {
    // 1. Verify app & worker running
    const workerPidPath = path.join(REPO_ROOT, "data/logs/worker.pid");
    expect(fs.existsSync(workerPidPath)).toBe(true);
    const workerPid = Number.parseInt(fs.readFileSync(workerPidPath, "utf-8").trim(), 10);
    expect(Number.isFinite(workerPid)).toBe(true);

    // 2. Create project in Content Library
    await page.goto("/library");
    await page.getByLabel("Project Title").fill("Sprint 2 Technical QC Demo");
    await page.getByLabel("Topic Tag").fill("technical_qc");
    await page.getByLabel("Language").selectOption("en");
    await page.getByRole("button", { name: "Create" }).click();
    await expect(page.getByText("Sprint 2 Technical QC Demo")).toBeVisible();

    await page.getByRole("link", { name: /Open/ }).first().click();
    await expect(page).toHaveURL(/\/projects\/[0-9a-f-]+$/);
    const projectUrl = page.url();

    // 3. Import synthetic video (reference_readonly)
    await page.getByRole("button", { name: "Local Disk Path" }).click();
    await page.getByLabel("Absolute local file path (.mp4 or .mov)").fill(sampleVideoPath);
    await page.getByRole("button", { name: "Ingest & Inspect Metadata" }).click();
    await expect(page.getByTestId("media-sha256")).toHaveText(origSha256);
    await expect(page.getByTestId("analysis-empty-state")).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "01-project-no-analysis.png"), fullPage: true });

    // 4-6. Start technical analysis & wait for real worker completion
    await page.getByTestId("btn-analyse-video").click();
    await expect(page.getByTestId("analysis-summary-grid")).toBeVisible({ timeout: 25_000 });
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "02-analysis-completed-overview.png"), fullPage: true });

    // 7. Inspect stored measurements & timeline markers
    await expect(page.getByTestId("analysis-summary-grid")).toContainText("LUFS");
    await expect(page.getByTestId("analysis-summary-grid")).toContainText("cuts");
    const timelineTrack = page.getByTestId("interactive-timeline-track");
    await expect(timelineTrack).toBeVisible();
    await expect(page.getByTestId("observations-list")).toBeVisible();

    // Focus/hover a timeline marker to verify tooltip update
    const cutMarker = page.locator('[data-testid^="timeline-marker-scene_cut-"]').first();
    await expect(cutMarker).toBeVisible();
    await cutMarker.hover();
    await cutMarker.focus();
    await expect(page.getByTestId("timeline-tooltip")).toContainText("scene cut");
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "03-timeline-tooltip-and-cards.png"), fullPage: true });

    // 8-10. Click observation jump button & verify <video>.currentTime actually seeks
    const jumpSceneBtn = page.getByTestId("jump-to-scene_cut").first();
    await jumpSceneBtn.click();
    const soughtTime = await page.locator("video").evaluate((v: HTMLVideoElement) => v.currentTime);
    expect(soughtTime).toBeGreaterThan(1.0);
    await expect(page.getByTestId("video-current-time")).toContainText(soughtTime.toFixed(2));

    // Change playback speed and verify video.playbackRate
    await page.getByLabel("Playback speed").selectOption("1.5");
    const pRate = await page.locator("video").evaluate((v: HTMLVideoElement) => v.playbackRate);
    expect(pRate).toBe(1.5);

    // 11. Filter observations to Scene Cuts, then Silence, then All
    await page.getByTestId("timeline-filter-scene").click();
    await expect(page.getByTestId("observation-card-pause")).toHaveCount(0);
    await expect(page.getByTestId("observation-card-scene_cut").first()).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "04-filtered-scene-cuts.png"), fullPage: true });

    await page.getByTestId("timeline-filter-all").click();
    await expect(page.getByTestId("observation-card-pause").first()).toBeVisible();

    // Accessibility check on full Sprint 2 technical studio page
    const studioAxe = await new AxeBuilder({ page }).analyze();
    expect(studioAxe.violations).toEqual([]);

    // 12. Reanalyse video
    await page.getByTestId("btn-analyse-video").click();
    await expect(page.getByTestId("analysis-summary-grid")).toBeVisible({ timeout: 25_000 });

    // 13. Cancel an active analysis on a second Edit v2 using 45s 1080p clip
    await page.getByRole("button", { name: "New Edit Version" }).click();
    await expect(page.getByRole("tab", { name: /Edit v2/ })).toHaveAttribute("aria-selected", "true");
    await page.getByRole("button", { name: "Local Disk Path" }).click();
    await page.getByLabel("Absolute local file path (.mp4 or .mov)").fill(longCancelVideoPath);
    await page.getByRole("button", { name: "Ingest & Inspect Metadata" }).click();
    await expect(page.getByTestId("analysis-empty-state")).toBeVisible();

    await page.getByTestId("btn-analyse-video").click();
    const cancelBtn = page.getByTestId("btn-cancel-analysis");
    await expect(cancelBtn).toBeVisible({ timeout: 5_000 });
    await cancelBtn.click();
    await expect(page.getByTestId("analysis-cancelled-banner")).toBeVisible({ timeout: 10_000 });
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "05-cancelled-job-state.png"), fullPage: true });

    // Switch back to Edit v1 and verify persisted completed results
    await page.getByRole("tab", { name: /Edit v1/ }).click();
    await expect(page.getByTestId("analysis-summary-grid")).toBeVisible();

    // 14-15. Restart FastAPI backend & worker daemon cleanly, reload browser, verify persistence
    for (const [label, port, pyArgs] of [
      ["api", 8000, ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"]],
      ["worker", null, ["-m", "app.worker"]],
    ] as const) {
      const pidFile = path.join(REPO_ROOT, `data/logs/${label}.pid`);
      if (fs.existsSync(pidFile)) {
        const oldPid = Number.parseInt(fs.readFileSync(pidFile, "utf-8").trim(), 10);
        if (Number.isFinite(oldPid)) {
          try {
            process.kill(oldPid, "SIGTERM");
          } catch {
            // already exited
          }
        }
      } else if (port) {
        try {
          const out = execFileSync("lsof", ["-ti", `:${port}`], { encoding: "utf-8" }).trim();
          for (const p of out.split(/\s+/).filter(Boolean)) {
            process.kill(Number.parseInt(p, 10), "SIGTERM");
          }
        } catch {
          // no listener
        }
      }
      await page.waitForTimeout(400);
      const outLog = fs.openSync(path.join(REPO_ROOT, `data/logs/${label}_stdout.log`), "a");
      const child = spawn(path.join(API_DIR, ".venv/bin/python"), [...pyArgs], {
        cwd: API_DIR,
        detached: true,
        stdio: ["ignore", outLog, outLog],
      });
      child.unref();
      fs.writeFileSync(pidFile, String(child.pid));
    }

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
    await page.getByRole("tab", { name: /Edit v1/ }).click();
    await expect(page.getByTestId("analysis-summary-grid")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("observations-list")).toBeVisible();

    // 16. Delete test project cleanly and confirm original media integrity
    await page.getByRole("button", { name: "Delete Project" }).click();
    const confirmInput = page.getByLabel(/Type DELETE .* to confirm/);
    await expect(confirmInput).toBeVisible();
    const expectedPhrase = (await confirmInput.getAttribute("placeholder")) ?? "";
    await confirmInput.fill(expectedPhrase);
    await page.getByRole("button", { name: "Confirm Delete" }).click();
    await expect(page).toHaveURL(/\/library$/);

    expect(sha256File(sampleVideoPath)).toBe(origSha256);
    expect(fs.statSync(sampleVideoPath).mtimeMs).toBe(origMtimeMs);
  });
});
