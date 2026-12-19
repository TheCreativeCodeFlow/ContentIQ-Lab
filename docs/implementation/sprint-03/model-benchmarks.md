# Apple M5 Metal Whisper Benchmarks (`TSK-009`)

**Script:** [`scripts/benchmark_whisper_models.py`](../../../scripts/benchmark_whisper_models.py)  
**Evidence:** [`EVD-004-whisper-benchmarks.json`](../../evidence/checks/sprint-03/EVD-004-whisper-benchmarks.json)

---

## 1. Benchmark Methodology

Reproducible 8-scenario synthetic TTS + FFmpeg test suite (`SP-EN`, `SP-HI`, `SP-HINGLISH`, `SP-BGM`, `SP-QUIET -18dB`, `SP-FAST 250 WPM`, `SP-SILENCE`, `SP-MULTISPEAKER`) plus a `27.91s` continuous speech benchmark (`long_clip_bench`), wrapped with macOS `/usr/bin/time -l` to measure per-process `maximum resident set size`.

## 2. Measured Long-Clip & Cancellation Results (Apple M5 Metal)

| Model | Model Size (MiB) | Audio (s) | Wall Time (s) | RTF | Load Time (ms) | Peak RSS (MiB) | Cancel Latency (ms) | Metal Active |
|---|---|---|---|---|---|---|---|---|
| `tiny` | 74.09 | 27.91 | 0.357 | 0.0128 | 59.47 | 185.91 | 3.88 | `true` |
| `base` | 141.10 | 27.91 | — | — | ~75 | 278.00 | — | `true` |
| **`small`** | **465.01** | **27.91** | **1.272** | **0.0456** | **143.10** | **729.98** | **3.87** | **`true`** |

*(Exact per-clip measurements across all 24 runs are preserved in [`EVD-004-whisper-benchmarks.json`](../../evidence/checks/sprint-03/EVD-004-whisper-benchmarks.json). Cold first-run Metal shader compilation occurred once during initial tiny warmup (`10.7s`) and cached permanently in macOS Metal shader storage thereafter.)*

## 3. Critical Benchmark Findings Applied to Production

1. **UTF-8 BPE Token Splitting (`-ojf` vs `-oj`):** Enabling `--output-json-full` (`-ojf`) caused `whisper-cli` to emit partial multi-byte Hindi UTF-8 token sequences (`0xd9`), triggering strict UTF-8 decode failures. Production omits `-ojf` (segment timestamps only) and reads JSON bytes with `errors="replace"`.
2. **Pure-Silence Hallucination (`SP-SILENCE`):** `small` emitted `"you"` on 4.0s pure silence (`anullsrc`). Production runs an exact PCM16 RMS/peak check in [`audio_extract.py`](../../../apps/api/app/services/transcription/audio_extract.py) and skips decoding when `RMS <= -60 dBFS` and `peak <= -50 dBFS`.
