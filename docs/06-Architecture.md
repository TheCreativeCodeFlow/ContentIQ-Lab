# ContentIQ Lab — System Architecture Specification

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Status:** Draft for Review (Pre-Implementation)  
**Purpose:** Define ContentIQ Lab's context, component, deployment, and end-to-end sequence architectures, trust boundaries, local processing model, job reliability, observability, scaling triggers, and dependency justifications.  
**Dependencies:** [02-SRS.md](./02-SRS.md), [03-Requirements.md](./03-Requirements.md), [decisions.md](./decisions.md), [claims.csv](./evidence/claims.csv)  

---

## 1. Architectural Drivers & Constraints

- **Local-First Privacy (`BRIEF-01`, `NFR-001`):** Unpublished DaVinci Resolve exports (`.mp4`/`.mov`), transcripts, and personal performance logs stay on the creator's MacBook Air `[CLM-001]`, `[CLM-032]`.
- **Single-User Loopback Security (`CLM-036`):** Services bind strictly to `127.0.0.1` in M1–M3.
- **Memory-Safe Execution on Apple Silicon (`CLM-024`, `CLM-029`, `CLM-033`):** Hardware RAM (8 GB vs 16 GB) is unverified; heavy ML pipelines (`whisper.cpp`, M3 Ollama) execute through a sequential (`max_concurrent_ml_jobs = 1`) local queue so memory does not swap-thrash.
- **Simplicity First (`BRIEF-01`, `CLM-035`):** Prefer native macOS local processes + PostgreSQL over heavy multi-container orchestration during M1–M2, while preserving clean service boundaries for optional Docker Compose packaging.

---

## 2. System Context Diagram (C4 Level 1)

```mermaid
flowchart TB
    Creator["Independent Creator (MacBook Air Browser)"]
    DaVinci["DaVinci Resolve Exports (.mp4 / .mov)"]
    CSVFiles["YouTube Studio & Meta Business Suite CSVs"]
    App["ContentIQ Lab (Localhost 127.0.0.1 Web + API + Worker)"]
    LocalModels["Local Model Weights (whisper.cpp / M3 Ollama)"]
    ExtAPIs["YouTube Analytics & IG Graph APIs (M4 Optional, Disabled in M1-M3)"]

    Creator -->|"Reviews UI, corrects script, logs hours"| App
    DaVinci -->|"Read-only video ingestion"| App
    CSVFiles -->|"Manual upload & schema validation"| App
    App -->|"Offline local inference"| LocalModels
    App -.->|"M4 Only (Explicit Opt-in + OAuth)"| ExtAPIs
```

---

## 3. Component & Trust-Boundary Diagram

```mermaid
flowchart LR
    subgraph TB1["Trust Zone 1: Browser UI (127.0.0.1:3000)"]
        NextUI["Next.js App Router + TypeScript + Tailwind + shadcn/ui"]
        Charts["Apache ECharts + HTML5 Video Player"]
        NextUI --- Charts
    end

    subgraph TB2["Trust Zone 2: Local API & Job Engine (127.0.0.1:8000)"]
        FastAPI["FastAPI REST API (Pydantic v2 + Origin Guard)"]
        Analytics["Deterministic KPI & Cohort Engine (Pandas/NumPy)"]
        JobPoller["Postgres-Backed Async Worker (Single ML Concurrency Lock)"]
        FastAPI --> Analytics
        FastAPI --> JobPoller
    end

    subgraph TB3["Trust Zone 3: Local Persistence & Read-Only Media"]
        PG["PostgreSQL 16 (+ pgvector in M3)"]
        OrigFS["Original Media Files (Read-Only / SHA-256 Verified)"]
        DerivedFS["Derived Cache (16kHz WAV, Keyframes, Reports)"]
    end

    subgraph TB4["Trust Zone 4: Local Compute Binaries (Zero Outbound Net)"]
        FFmpeg["FFmpeg + OpenCV + Librosa"]
        Whisper["whisper.cpp (Metal/CoreML) / faster-whisper"]
        Ollama["Ollama Local LLM (M3 Optional)"]
    end

    NextUI -->|"HTTP JSON / Multipart (127.0.0.1)"| FastAPI
    FastAPI -->|"SQLAlchemy 2 + Alembic"| PG
    Analytics --> PG
    JobPoller --> PG
    JobPoller -->|"Read-only"| OrigFS
    JobPoller -->|"Write/Cleanup"| DerivedFS
    JobPoller --> FFmpeg
    JobPoller --> Whisper
    JobPoller -.->|"M3 Sequential Lock"| Ollama
```

### Trust Boundaries
1. **Browser <-> API (`127.0.0.1`):** Loopback-only HTTP; FastAPI enforces `Origin`/`Host` allowlist (`localhost`, `127.0.0.1`) on mutating routes (`NFR-002`). Media playback streams via byte-range HTTP (`Accept-Ranges: bytes`) from read-only source files so `<video>` seeks instantaneously without duplicating full video files.
2. **Worker <-> Original Media:** Worker opens source media read-only (`rb`) and validates `file_sha256` before processing (`FR-004`). Temporary WAV/thumbnail files live solely in `data/derived/{edit_id}/` for atomic cleanup.
3. **M4 External Boundary (Deferred):** Disabled by default (`ENABLE_LIVE_API_SYNC=false`); requires user OAuth consent and OS Keychain token storage (`FR-023`).

---

## 4. Upload-to-Report Sequence Diagram (End-to-End Flow)

```mermaid
sequenceDiagram
    actor C as Creator
    participant UI as Next.js UI
    participant API as FastAPI
    participant DB as PostgreSQL
    participant W as Local Worker
    participant FM as FFmpeg / whisper.cpp

    C->>UI: Create Edit v1 + Log 1.5h + Select .mov export
    UI->>API: POST /api/v1/edits/{id}/media (path or file)
    API->>DB: Save edit_versions (SHA-256, production_hours=1.5)
    C->>UI: Click Run Technical Analysis + Transcribe (Hinglish)
    API->>DB: Insert analysis_jobs (status=queued)
    W->>DB: Claim job via SELECT ... FOR UPDATE SKIP LOCKED
    W->>FM: Run ffprobe + silencedetect + blackdetect + ebur128 + scdet
    FM-->>W: Timestamped JSON/log telemetry
    W->>FM: Extract 16kHz mono WAV -> whisper.cpp (Hinglish)
    FM-->>W: Timestamped transcript segments
    W->>DB: Persist technical_observations + transcript_segments (status=succeeded)
    UI->>API: Poll/SSE job status & fetch timeline
    C->>UI: Click 14.2s black_frame -> Seek video & edit transcript
    C->>UI: Publish v2 & import 48h CSV -> Run Same-Age Comparison & Experiment Eval
    API->>DB: Deduplicate snapshots, compute KPIs, record Experiment verdict
    API-->>UI: Render Comparison, Experiment Outcome & Markdown/JSON Report
```

---

## 5. Deployment Options & Candidate Stack Evaluation

### 5.1 Deployment Topology
- **Primary Recommended Deployment (M1–M3): Native macOS Local Stack**
  - PostgreSQL (`Homebrew postgresql@16`) + Python `venv` (FastAPI + worker) + Node.js (Next.js) + Homebrew `ffmpeg` + `whisper.cpp` (compiled with Apple Silicon Metal support `CLM-024`).
  - **Why native over Docker-first for ML on macOS?** Docker Desktop on macOS runs inside a Linux VM without native Apple Metal GPU pass-through for `whisper.cpp` or Ollama (`CLM-024`, `CLM-029`). Running PostgreSQL via Homebrew or Docker while executing `whisper.cpp`/FFmpeg natively on macOS preserves Metal acceleration and minimizes VM RAM overhead on an 8–16 GB MacBook Air `[CLM-033]`.
  - **Optional Reproducible Packaging (`M2+`):** Provide `docker-compose.yml` for PostgreSQL/pgvector and optional Linux deployment, documenting the macOS Metal trade-off transparently (`ADR-003`).

### 5.2 Candidate Stack Justification (`BRIEF-01`)

| Candidate Technology | License (`CLM-030`) | Decision | Milestone | Justification & Simpler Alternative Evaluation |
|---|---|---|---|---|
| **Next.js + TypeScript + Tailwind + shadcn/ui** | MIT | **Adopt** | M1 | Fast App Router UI, strict TS parity with OpenAPI (`NFR-009`), accessible primitives (`NFR-008`). |
| **Apache ECharts** | Apache 2.0 (`SRC-021`) | **Adopt** | M2 | Rich time-series, scatter/cohort, and range/uncertainty charts; pair with HTML data tables for screen readers. |
| **FastAPI** | MIT (`SRC-019`) | **Adopt** | M1 | Pydantic v2 validation, OpenAPI 3.1 generation, async I/O (`CLM-030`). |
| **PostgreSQL + SQLAlchemy 2 + Alembic** | PostgreSQL / MIT | **Adopt** | M1 | Strong relational constraints, `FOR UPDATE SKIP LOCKED` job queue, seamless upgrade path to `pgvector`. (Simpler alternative: SQLite lacks `pgvector` and concurrent writer ergonomics, though viable if DB-only MVP were ever forced.) |
| **FFmpeg** | LGPL v2.1+ / GPL (`SRC-007`) | **Adopt (subprocess)** | M1 | Deterministic `silencedetect`, `blackdetect`, `ebur128`, `scdet` (`CLM-021`); subprocess isolation avoids GPL binary linking (`CLM-022`). |
| **OpenCV + Librosa** | Apache 2.0 / ISC (`SRC-022`) | **Adopt (targeted)** | M1–M2 | Supplemental frame brightness/motion cues and RMS/onset envelopes where FFmpeg text logs are coarse; keep lazy-imported to reduce startup RAM. |
| **Whisper (`whisper.cpp` primary, `faster-whisper` fallback)** | MIT (`SRC-009`) | **Adopt** | M2 | Local offline EN/HI/Hinglish transcription (`CLM-023`); `whisper.cpp` unlocks Apple Silicon Metal (`CLM-024`). |
| **Pandas + NumPy** | BSD-3 | **Adopt** | M2 | CSV parsing, safe nullable/denominator vector arithmetic, cohort matching (`FR-012`–`FR-015`). |
| **pytest + Playwright** | MIT / Apache 2.0 (`SRC-023`) | **Adopt** | M1–M2 | Automated unit, integration, API, E2E seek, and accessibility checks. |
| **pgvector** | PostgreSQL (`SRC-020`) | **Defer to M3** | M3 | Zero extra vector DB daemon needed; activates inside existing PostgreSQL for transcript/experiment retrieval. |
| **Ollama** | MIT (`SRC-018`) | **Defer to M3** | M3 | Local LLM explanations grounded in SQL queries (`CLM-029`); deferred from M1–M2 to keep RAM footprint safe and avoid ungrounded prose in core MVP. |
| **Celery + Redis** | BSD-3 / Redis 7.4–7.8: RSALv2+SSPLv1 (non-OSI); Redis 8+: RSALv2+SSPLv1+AGPLv3 (`SRC-023`) | **Defer / Replace in M1–M2** | M4 (or Scaling Trigger) | **Simpler Alternative Adopted (`CLM-035`):** PostgreSQL `analysis_jobs` table (`SKIP LOCKED`) + single-process Python worker gives durable retries & zero broker RAM/copyleft overhead (`ADR-001`). Revisit only if multi-worker concurrency is needed (prefer Valkey BSD-3 or Redis 8 AGPLv3 with compliance review). |
| **scikit-learn + XGBoost** | BSD-3 / Apache 2.0 (`SRC-023`) | **Defer to M4 (Gated)** | M4 | Disabled until provisional `>= 30` `content_group_id` gate (`[PROPOSED HEURISTIC]`) and leakage-free CV beat baseline (`CLM-004`, `CLM-028`). |
| **Docker** | Apache 2.0 | **Optional (DB / Linux parity)** | M1–M2 | Use for PostgreSQL + `pgvector` container or CI test DB; keep FFmpeg/`whisper.cpp` native on macOS for Metal speed. |

---

## 6. Reliability, Observability & Scaling Triggers

- **Job Idempotency & Retries:** Jobs store `input_hash`; re-triggering identical analysis with unchanged `file_sha256` + params returns existing succeeded job unless `force=true`. Transient failures retry up to 3 times with exponential backoff (`5s, 20s, 60s`).
- **Orphan & Temp Cleanup:** Worker writes temp artifacts under `data/derived/.tmp/{job_id}/` and atomically moves outputs on success; startup sweep removes stale `.tmp` directories older than 1 hour and resets crashed `running` jobs (`02-SRS §6`).
- **Observability:** Structured JSON logs (`timestamp`, `job_id`, `edit_id`, `stage`, `duration_ms`, `peak_rss_mb`) written to `data/logs/app.log` with log rotation (`max 5 x 10MB`), plus `/api/v1/health` reporting DB, FFmpeg, Whisper binary, and disk space.
- **Scaling Triggers (When to Evolve):**
  1. **Queue Trigger:** Migrate from Postgres `SKIP LOCKED` worker to **Valkey (BSD-3) + Celery** if daily batch imports exceed > 20 parallel videos or distributed workers are introduced.
  2. **Auth Trigger:** Introduce Passkey/JWT + TLS reverse proxy immediately if ever bound beyond `127.0.0.1` (`02-SRS §2.1`).
  3. **Storage Trigger:** Add S3-compatible object storage only if multi-device sync is added post-M4.
