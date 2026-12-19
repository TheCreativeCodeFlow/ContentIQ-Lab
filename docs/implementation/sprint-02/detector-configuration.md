# Detector Configuration & Review Thresholds

**Schema:** `TechnicalAnalysisConfig` in [`apps/api/app/services/analyzers/config.py`](../../../apps/api/app/services/analyzers/config.py)  
**Provenance Storage:** `analysis_jobs.config_json` & `technical_observations.threshold_value`

---

## 1. Configurable Parameters & Valid Bounds

| Parameter | Default | Valid Range | Meaning & Engineering Rationale |
|---|---|---|---|
| `silence_threshold_db` | `-35.0 dB` | `[-80.0, 0.0]` | RMS noise floor below which audio samples qualify as silence. Creators can lower/raise it per mic room noise floor via the UI `Thresholds` drawer. |
| `silence_min_duration_sec` | `0.4 s` | `[0.05, 30.0]` | Minimum continuous span to log a `pause` observation (avoids micro-breath false positives on speech cadence). |
| `black_min_duration_sec` | `0.25 s` | `[0.05, 30.0]` | Minimum dark-frame span (avoids single-frame flash false flags while capturing dip transitions & accidental gaps). |
| `black_pic_th` | `0.98` | `[0.50, 1.00]` | Fraction of frame pixels that must fall below `black_pix_th` (`98%`). |
| `black_pix_th` | `0.10` | `[0.00, 0.50]` | Normalized luminance threshold per pixel (`0..1`). |
| `scene_threshold` | `10.0` | `[1.0, 100.0]` | FFmpeg `scdet` score sensitivity (`0..100` scale; `10.0` matches FFmpeg default). |
| `audio_stream_index` | `0` | `[0, 16]` | Selects which audio track (`0:a:{idx}`) to analyse in multi-track exports (falls back safely to `0` if index exceeds track count). |
| `true_peak_review_threshold_dbtp` | `-1.0 dBTP` | `[-12.0, 3.0]` | Headroom review flag for lossy AAC/Opus platform transcoding safety; **NOT** a platform loudness target. |
| `loudness_dip_drop_lu` | `12.0 LU` | `[3.0, 36.0]` | Short-term loudness drop below integrated `I:` (`LU`) needed to flag a `loudness_dip` dialogue check. |
| `loudness_dip_min_duration_sec` | `1.5 s` | `[0.4, 30.0]` | Minimum continuous span for `loudness_dip`. |

## 2. Distinction Between Facts, Thresholds & Suggestions

1. **Measured Facts:** `start_ms`, `end_ms`, `duration_ms`, `metric_value`, `unit` (`LUFS`, `LU`, `dBFS`, `dBTP`, `s`, `scd_score`). Never rounded away or fabricated.
2. **Configurable Thresholds:** Stored alongside each observation (`threshold_value`) and job (`config_json`) so re-runs are 100% reproducible.
3. **Suggested Review Actions:** Grounded prompts (*"Review whether this pause supports the intended pacing"*) avoiding arbitrary causal/viral claims or synthetic confidence percentages.
