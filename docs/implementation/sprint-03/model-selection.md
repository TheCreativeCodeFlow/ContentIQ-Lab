# Whisper Model Selection & Provenance (`TSK-009`)

**Evidence:** [`EVD-003-model-provenance.json`](../../evidence/checks/sprint-03/EVD-003-model-provenance.json), [`EVD-004-whisper-benchmarks.json`](../../evidence/checks/sprint-03/EVD-004-whisper-benchmarks.json)

---

## 1. Installed Multilingual GGML Models

All three candidate multilingual models are sourced from `ggerganov/whisper.cpp` (MIT License) with verified checksums:

| Tier | Filename | Size (MiB) | SHA-1 | SHA-256 Prefix | English / Hindi Behaviour |
|---|---|---|---|---|---|
| `tiny` | `ggml-tiny.bin` | 74.09 | `bd577a113a864445d4c299885e0cb97d4ba92b5f` | `be07e048...` | Fast draft; `0.1875` EN WER; Romanizes Hindi phonetically |
| `base` | `ggml-base.bin` | 141.10 | `465707469ff3a37a2b9b8d8f89f2f99de7299dac` | `60ed5bc3...` | `0.0` EN clean WER; outputs Perso-Arabic script on Hindi audio |
| **`small`** *(Default)* | `ggml-small.bin` | **465.01** | `55356645c2b361a969dfd0ef2c5a50d530afd8d5` | `1be3a9b2...` | **`0.0` EN WER across all 5 EN conditions; proper Devanagari on Hindi** |

English-only variants (`*.en.bin`) were intentionally excluded per `ADR-004` so Hindi and code-mixed creator audio never hits an English-locked tokenizer.

## 2. Selection Rationale (`small` as Default)

- `tiny` and `base` failed Devanagari script fidelity on Hindi audio (`SP-HI`), whereas `small` produced coherent Devanagari (`नमस्ती ... आज हम ... लोकल`) while maintaining `0.0` WER across clean, BGM-mixed, quiet (`-18 dB`), fast (`250 WPM`), and multi-speaker English clips.
- On MacBook Air M5 Metal, `small` executes in `1.272s` on a `27.91s` speech fixture (`RTF = 0.0456`, ~22x faster than real time) using `729.98 MiB` peak RSS—roughly `16%` of the `4.5 GiB` `NFR-005` ceiling—with `3.87 ms` `SIGTERM` cancellation latency.
- `tiny` and `base` remain user-selectable in `TranscriptWorkspace` and `/edits/{edit_id}/jobs/transcribe`.
