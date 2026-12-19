# Interactive Video Analysis UI (`TSK-007`)

**Components:**
- [`apps/web/src/components/MediaWorkspace.tsx`](../../../apps/web/src/components/MediaWorkspace.tsx)
- [`apps/web/src/components/InteractiveTimeline.tsx`](../../../apps/web/src/components/InteractiveTimeline.tsx)
- [`apps/web/src/components/TechnicalAnalysisPanel.tsx`](../../../apps/web/src/components/TechnicalAnalysisPanel.tsx)
- [`apps/web/src/app/projects/[id]/page.tsx`](../../../apps/web/src/app/projects/[id]/page.tsx)

---

## 1. Delivered Capabilities

1. **Upgraded Video Player (`MediaWorkspace.tsx`):**
   - HTTP `206` byte-range streaming via `/api/v1/edits/{id}/media/stream`.
   - Play/Pause, `-1.0s`/`+1.0s`, numeric seek, playback speed selector (`0.5x`–`2.0x`), mute + volume range slider, live `current / duration` readout (`MM:SS.hh`), keyboard shortcuts (`Space`/`K`, `J`/`ArrowLeft`, `L`/`ArrowRight`), and external seek sync (`seekSignal`).
   - Unsupported browser codec banner informing creators that FFmpeg backend analysis works independently of inline browser preview codecs.
2. **Interactive Timeline (`InteractiveTimeline.tsx`):**
   - Scaled `[0, durationMs]` horizontal track synced with the live video playhead (`timeline-playhead`).
   - Uses **both** distinct colors **and** symbolic badges (`⏸` Silence, `■` Black Frames, `◆` Scene Cuts, `♪` Audio & Loudness) with z-order prioritization on point markers so overlapping intervals remain clickable.
   - Keyboard arrow navigation (`ArrowLeft`/`ArrowRight` between markers) + `aria-live="polite"` inspection tooltip + track-click seeking.
3. **Analysis Controls, Summary & 9 UI States (`TechnicalAnalysisPanel.tsx`):**
   - Handles all 9 documented states: `no_analysis`, `queued`, `processing` (genuine backend progress + indeterminate bar when `progress_pct === null`), `completed`, `cancelled`, `failed`, `no_observations`, `partially_available` (no audio stream), and `unsupported_preview_codec`.
   - Displays genuine factual measurements grid (`Video Stream`, `Detected Silence`, `Black Frames & Scenes`, `EBU R128 Loudness & Peaks`) and clickable observation cards seeking `<video>.currentTime`.
4. **Visual Evidence:** 5 sanitized Playwright screenshots under `docs/evidence/checks/sprint-02/screenshots/`.
