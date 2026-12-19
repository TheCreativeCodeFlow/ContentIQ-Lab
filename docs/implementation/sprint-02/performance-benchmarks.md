# Performance Benchmarks — Apple M5 Hardware Verification (`NFR-004`)

**Benchmark Script:** [`scripts/benchmark_analysis.py`](../../../scripts/benchmark_analysis.py)  
**Raw Measurements:** [`EVD-005-performance-benchmarks.json`](../../evidence/checks/sprint-02/EVD-005-performance-benchmarks.json)

---

## 1. Test Hardware & Environment Conditions

- **Processor:** Apple M5 (`arm64`, 10 logical CPUs)
- **Unified Memory:** 16.0 GiB
- **OS:** macOS 27.2.1 (`darwin`)
- **Codec Profile:** H.264 (`libx264 -preset ultrafast -pix_fmt yuv420p`) + AAC 48 kHz stereo @ 30 fps
- **FFmpeg Configuration:** `static-ffmpeg` v7.0 (`darwin_arm64`, `--enable-gpl`) running dual single-pass decode (`asplit=2` audio + `split=2` video)

## 2. Measured Processing & Resource Results (2026-12-19)

| Benchmark Case | File Size | Runs (s) | Mean Duration | Real-Time Factor (`Proc/Media`) | Peak Child RSS | NFR-004 Gate (`<=15s` on 60s 1080p) |
|---|---|---|---|---|---|---|
| **15s 1080p (`1920x1080`)** | 27.85 MB | `0.453` (mean of 2) | **0.453s** | `0.0302x` | 274.86 MB | — |
| **30s 1080p (`1920x1080`)** | 55.74 MB | `0.615` (mean of 2) | **0.615s** | `0.0205x` | 274.86 MB | — |
| **60s 1080p (`1920x1080`)** | 111.48 MB | `0.891` (mean of 2) | **0.891s** | **`0.0149x`** | 274.86 MB | **PASS (16.8x headroom)** |
| **180s 1080p (`1920x1080`)** | 334.41 MB | `2.599` (1 run) | **2.599s** | `0.0144x` | 277.14 MB | — |
| **60s 4K (`3840x2160`)** | 434.87 MB | `2.667` (1 run) | **2.667s** | `0.0444x` | 824.58 MB | — |

## 3. Worker Queue & Cancellation Latency (`contentiq_lab_test`)

- **Queue Claim Delay:** `0.21 ms`
- **End-to-End Worker Execute + PostgreSQL Commit (`15s 1080p`):** `541.47 ms`
- **Live Mid-FFmpeg Cancellation Latency (`30s 1080p`):** **`210.14 ms`** (`0.21s`, well inside `<3.0s` `TST-INT-004` limit)
- **Peak Derived Temp Storage (`temp_bytes_peak`):** `0 bytes` (in-memory null sink + `-progress pipe:1`, zero intermediate WAV/image writes)
