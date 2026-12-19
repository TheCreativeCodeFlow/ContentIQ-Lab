# Synthetic Test Dataset & Accuracy Results (`TSK-008`)

**Generator & Verifier:** [`scripts/generate_and_verify_fixtures.py`](../../../scripts/generate_and_verify_fixtures.py)  
**Machine-Readable Evidence:** [`EVD-004-synthetic-accuracy.json`](../../evidence/checks/sprint-02/EVD-004-synthetic-accuracy.json)

---

## 1. Documented Tolerances

- **Silence (`silencedetect`):** AAC frame priming (`~21–47ms` per 1024-sample frame at 48 kHz) justifies a `±150ms` boundary tolerance.
- **Black frames (`blackdetect`) & Scene cuts (`scdet`):** Frame interval quantization at 30 fps (`33.3ms/frame`) justifies `±100ms–150ms` tolerance.

## 2. All 14 Fixture Categories & Verified Results (2026-12-19)

| Fixture ID | Filename (Generated Scratch) | Expected Condition | Observed Outcome | Status |
|---|---|---|---|---|
| **FX-01** | `01_normal_continuous.mp4` | 0 silence, 0 black, 0 cuts, audio present | 0 silence, 0 black, 0 cuts, `-21.8 LUFS` | **PASS** |
| **FX-02** | `02_known_silence.mp4` | 1 pause `[1500, 3000ms]` (±150ms) | `[1500, 3000ms]` (`0ms` delta) | **PASS** |
| **FX-03** | `03_known_black.mp4` | 1 black `[1500, 2500ms]` (±150ms) | Detected accurately within tolerance | **PASS** |
| **FX-04** | `04_known_hard_cuts.mp4` | 2 cuts `[2000, 4000ms]`, median shot `2000ms` | `[2000, 4000ms]`, median `2000ms` (`0ms` delta) | **PASS** |
| **FX-05** | `05_no_audio_stream.mp4` | `audio_present=false`, `integrated_lufs=null`, visual passes | Audio skipped (`no_audio_stream`), `audio_unavailable` emitted | **PASS** |
| **FX-06** | `06_entirely_silent.mp4` | `entirely_silent=true`, `integrated_lufs=null` | `entirely_silent=true`, `digital_silence_floor` handled | **PASS** |
| **FX-07** | `07_entirely_black.mp4` | `entirely_black=true`, `black_count=1` | `entirely_black=true`, `black_count=1` | **PASS** |
| **FX-08** | `08_portrait_9_16.mp4` | `orientation=portrait`, `720x1280` | `portrait`, `720x1280` | **PASS** |
| **FX-09** | `09_landscape_16_9.mp4` | `orientation=landscape`, `1280x720` | `landscape`, `1280x720` | **PASS** |
| **FX-10** | `10_variable_fps.mp4` | Mixed 15fps+60fps stream completes | Completed cleanly (`duration_ms >= 2800`) | **PASS** |
| **FX-11** | `11_very_short.mp4` | 0.5s clip completes cleanly | Completed without EBU <3s error | **PASS** |
| **FX-12** | `12_malformed.mp4` | Rejects cleanly as `CORRUPTED_MEDIA` | Raised `CORRUPTED_MEDIA` deterministically | **PASS** |
| **FX-13** | `13_multi_observation.mp4` | Pause + black `[0, 1200ms]`, >=2 cuts | `[0, 1200ms]` pause & black, 2 cuts `[1200, 3000ms]` | **PASS** |
| **FX-14** | `14_longer_benchmark_ref.mp4` | 15s 720p reference completes | `15000ms`, SHA-256 unchanged | **PASS** |

*Note: Generated media files live strictly inside ephemeral OS `TemporaryDirectory()` during verification so zero large binaries enter Git.*
