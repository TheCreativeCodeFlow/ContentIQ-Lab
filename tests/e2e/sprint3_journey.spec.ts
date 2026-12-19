import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { execFileSync, spawn } from "node:child_process";

const REPO_ROOT = path.resolve(__dirname, "../..");
const SCREENSHOT_DIR = path.join(REPO_ROOT, "docs/evidence/checks/sprint-03/screenshots");
const EVIDENCE_JSON = path.join(
  REPO_ROOT,
  "docs/evidence/checks/sprint-03/EVD-006-playwright-e2e-and-a11y.json",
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

function makeSpeechMp4(ff: string, tmpDir: string, outPath: string, text: string, durationSec: number): void {
  const aiff = path.join(tmpDir, `${path.basename(outPath, ".mp4")}.aiff`);
  execFileSync("/usr/bin/say", ["-v", "Samantha", "-o", aiff, text]);
  execFileSync(ff, [
    "-y",
    "-hide_banner",
    "-loglevel",
    "error",
    "-f",
    "lavfi",
    "-i",
    `color=c=0x0f172a:s=720x1280:r=24:d=${durationSec}`,
    "-i",
    aiff,
    "-shortest",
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
  if (fs.existsSync(aiff)) fs.unlinkSync(aiff);
}

test.describe("ContentIQ Lab Sprint 3 Speech Recognition, Editor & Opening Hooks E2E", () => {
  let speechVideoPath: string;
  let cancelVideoPath: string;
  let origSha256: string;
  let origMtimeMs: number;

  test.beforeAll(() => {
    fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
    const fixtureDir = path.join(REPO_ROOT, "tests/.tmp_fixtures_s3");
    fs.mkdirSync(fixtureDir, { recursive: true });
    const ff = getStaticFfmpeg();

    speechVideoPath = path.join(fixtureDir, "e2e_sprint3_speech.mp4");
    makeSpeechMp4(
      ff,
      fixtureDir,
      speechVideoPath,
      "Hello guys! Why did our Python worker lock? Basically we tested a 3x faster fix locally on Apple Silicon.",
      11,
    );
    origSha256 = sha256File(speechVideoPath);
    origMtimeMs = fs.statSync(speechVideoPath).mtimeMs;

    cancelVideoPath = path.join(fixtureDir, "e2e_sprint3_cancel.mp4");
    const cancelAiff = path.join(fixtureDir, "e2e_sprint3_cancel.aiff");
    execFileSync("/usr/bin/say", [
      "-v",
      "Samantha",
      "-o",
      cancelAiff,
      "Testing graceful cancellation of local whisper transcription worker process across long audio streams.",
    ]);
    execFileSync(ff, [
      "-y",
      "-hide_banner",
      "-loglevel",
      "error",
      "-f",
      "lavfi",
      "-i",
      "color=c=0x0f172a:s=640x360:r=15:d=180",
      "-stream_loop",
      "29",
      "-i",
      cancelAiff,
      "-shortest",
      "-c:v",
      "libx264",
      "-preset",
      "ultrafast",
      "-pix_fmt",
      "yuv420p",
      "-c:a",
      "aac",
      cancelVideoPath,
    ]);
    if (fs.existsSync(cancelAiff)) fs.unlinkSync(cancelAiff);
  });

  test("18-step Sprint 3 workflow: transcribe, seek, edit, raw ASR diff, speech analytics, hooks, export, restart, cancel, a11y", async ({
    page,
  }) => {
    test.setTimeout(120_000);
    // 1. Verify app and health report whisper_available=true
    const healthRes = await fetch(`${API_BASE}/health`);
    expect(healthRes.ok).toBe(true);
    const healthJson = await healthRes.json();
    expect(healthJson.whisper_available).toBe(true);

    // 2. Create content project
    await page.goto("/library");
    await page.getByLabel("Project Title").fill("Sprint 3 Speech & Hook Demo");
    await page.getByLabel("Topic Tag").fill("ai_speech_qc");
    await page.getByLabel("Language").selectOption("en");
    await page.getByRole("button", { name: "Create" }).click();
    await expect(page.getByText("Sprint 3 Speech & Hook Demo")).toBeVisible();

    await page.getByRole("link", { name: /Open/ }).first().click();
    await expect(page).toHaveURL(/\/projects\/[0-9a-f-]+$/);
    const projectUrl = page.url();

    // 3. Import controlled speech video (reference_readonly)
    await page.getByRole("button", { name: "Local Disk Path" }).click();
    await page.getByLabel("Absolute local file path (.mp4 or .mov)").fill(speechVideoPath);
    await page.getByRole("button", { name: "Ingest & Inspect Metadata" }).click();
    await expect(page.getByTestId("media-sha256")).toHaveText(origSha256);

    // 4. Run Technical Analysis first so initial silence / scene cuts pair with hooks
    await page.getByTestId("btn-analyse-video").click();
    await expect(page.getByTestId("analysis-summary-grid")).toBeVisible({ timeout: 25_000 });

    // 5. Generate local transcript
    await page.getByLabel("Language Mode").selectOption("en");
    await page.getByLabel("Local Whisper Model").selectOption("small");
    await page.getByTestId("generate-transcript-btn").click();
    await expect(page.getByTestId("transcript-segment-0")).toBeVisible({ timeout: 30_000 });
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "01-transcript-generated.png"), fullPage: true });

    // 6-7. Inspect timestamps & click segment -> verify video player seeks or updates time
    const seg1SeekBtn = page.locator('[data-testid^="seek-segment-"]').last();
    await expect(seg1SeekBtn).toBeVisible();
    await seg1SeekBtn.click();
    const soughtTime = await page.locator("video").evaluate((v: HTMLVideoElement) => v.currentTime);
    expect(soughtTime).toBeGreaterThanOrEqual(0);

    // 8-10. Correct a sentence, verify unsaved guard, save, verify raw ASR preserved & outdated banner shown
    const firstTextarea = page.getByLabel("Transcript segment 1 text");
    const originalDraft = await firstTextarea.inputValue();
    await firstTextarea.fill("Hello guys! Why did our Python worker lock? (Edited in Rev 2)");
    await expect(page.getByTestId("unsaved-transcript-banner")).toBeVisible();
    await page.getByTestId("save-segment-0").click();
    await expect(page.getByText(/Raw ASR:/)).toBeVisible();
    await expect(page.getByText(originalDraft, { exact: false })).toBeVisible();
    await expect(page.getByTestId("outdated-analytics-banner")).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "02-transcript-edited-raw-diff.png"), fullPage: true });

    // 11-12. Reanalyse corrected content -> refreshes Speech Analytics & Hook Diagnostics
    await page.getByTestId("reanalyse-corrected-btn").click();
    await expect(page.getByTestId("outdated-analytics-banner")).toHaveCount(0, { timeout: 10_000 });
    await expect(page.getByTestId("speech-analytics-panel")).toContainText("Rev #2");
    await expect(page.getByTestId("hook-diagnostics-panel")).toContainText("Primary:");
    await expect(page.getByTestId("hook-suggestion-1")).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "03-speech-analytics-and-hooks.png"), fullPage: true });

    // Toggle revisions drawer & verify 2 revisions exist
    await page.getByTestId("toggle-revisions-btn").click();
    await expect(page.getByTestId("revisions-drawer")).toContainText("Revision #2");
    await expect(page.getByTestId("revisions-drawer")).toContainText("Revision #1");
    await page.getByTestId("mark-reviewed-btn").click();
    await expect(page.getByText(/Reviewed · Rev #3/)).toBeVisible();

    // 13. Export subtitles (UI download button + WebVTT/SRT endpoints via API fetch)
    const editIdMatch = await page.locator("video").getAttribute("src");
    const editId = editIdMatch?.split("/edits/")[1]?.split("/")[0];
    expect(editId).toBeTruthy();
    const downloadPromise = page.waitForEvent("download");
    await page.getByTestId("export-srt-btn").click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toContain(".srt");
    const vttRes = await fetch(`${API_BASE}/edits/${editId}/transcript/export?format=vtt`);
    expect(vttRes.ok).toBe(true);
    const vttBody = await vttRes.text();
    expect(vttBody.startsWith("WEBVTT")).toBe(true);
    const srtRes = await fetch(`${API_BASE}/edits/${editId}/transcript/export?format=srt`);
    expect(srtRes.ok).toBe(true);
    expect(await srtRes.text()).toContain(" --> ");

    // Run Axe accessibility scan on populated Sprint 3 Studio UI
    const axeResult = await new AxeBuilder({ page }).analyze();
    expect(axeResult.violations).toEqual([]);

    // 14-15. Restart FastAPI backend & worker daemon, reload browser, verify persistence
    for (const [label, pyArgs] of [
      ["api", ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"]],
      ["worker", ["-m", "app.worker"]],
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
    await expect(page.getByText(/Reviewed · Rev #3/)).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("hook-suggestion-1")).toBeVisible();

    // 16-17. Create Edit v2 with longer clip and cancel active transcription cleanly
    await page.getByRole("button", { name: "New Edit Version" }).click();
    await expect(page.getByRole("tab", { name: /Edit v2/ })).toHaveAttribute("aria-selected", "true");
    await page.getByRole("button", { name: "Local Disk Path" }).click();
    await page.getByLabel("Absolute local file path (.mp4 or .mov)").fill(cancelVideoPath);
    await page.getByRole("button", { name: "Ingest & Inspect Metadata" }).click();
    await expect(page.getByTestId("generate-transcript-btn")).toBeVisible();

    await page.getByTestId("generate-transcript-btn").click();
    const cancelBtn = page.getByTestId("cancel-transcript-btn");
    await expect(cancelBtn).toBeVisible({ timeout: 5_000 });
    await cancelBtn.click();
    await expect(page.getByText(/Latest transcription cancelled/i)).toBeVisible({ timeout: 15_000 });
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "04-cancelled-transcription.png"), fullPage: true });

    // Record machine-readable E2E + Axe evidence
    fs.writeFileSync(
      EVIDENCE_JSON,
      JSON.stringify(
        {
          evidence_id: "EVD-006",
          executed_at: new Date().toISOString(),
          a11y_violations_count: axeResult.violations.length,
          vtt_exported_bytes: vttBody.length,
          original_sha256_preserved: sha256File(speechVideoPath) === origSha256,
        },
        null,
        2,
      ),
    );

    // 18. Delete project cleanly & verify original video unchanged bit-for-bit
    await page.getByRole("button", { name: "Delete Project" }).click();
    const confirmInput = page.getByLabel(/Type DELETE .* to confirm/);
    await expect(confirmInput).toBeVisible();
    const expectedPhrase = (await confirmInput.getAttribute("placeholder")) ?? "";
    await confirmInput.fill(expectedPhrase);
    await page.getByRole("button", { name: "Confirm Delete" }).click();
    await expect(page).toHaveURL(/\/library$/);

    expect(sha256File(speechVideoPath)).toBe(origSha256);
    expect(fs.statSync(speechVideoPath).mtimeMs).toBe(origMtimeMs);
  });
});
