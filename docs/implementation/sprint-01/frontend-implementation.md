# Sprint 1 — Frontend Implementation (`apps/web`)

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Framework:** Next.js `15.5.29`, React `19`, TypeScript `5.8.3`, Tailwind CSS `v4`, Vitest `3.2.7`  
**URL:** `http://127.0.0.1:3001`  

## 1. Implemented Pages & Capabilities

1. **Overview (`/`):** Live PostgreSQL counts (`total_projects`, `total_imported_videos`, `total_production_hours`), weekly budget display, onboarding guidance when empty, recent projects, and recent database activity (zero fake analytics).
2. **Content Library (`/library`):** Create projects (`title`, `topic_tag`, `primary_language`, `description`), search/filter by title or topic, and open project workspaces.
3. **Content Project Details (`/projects/[id]`):** Update project metadata, view/create Edit Versions (`v1`, `v2`, ...), integrated Video Import & Preview + Production Time Log, and native `<dialog>` cascade delete confirmation with dry-run impact preview and typed `DELETE <slug>` guard.
4. **Video Import & Preview (`/media` & `/projects/[id]`):** Upload `.mp4`/`.mov` or ingest local path (`reference_readonly` / `managed_copy`), view SHA-256 checksum, resolution, FPS, codecs, duration, duplicate flag, and play/seek via HTML5 `<video>` byte-range streaming (`-1.0s`, `+1.0s`, custom timestamp jump).
5. **Production Time Tracker (`/time-tracker` & `/projects/[id]`):** Create, update, and delete entries across `research`, `scriptwriting`, `recording`, `editing`, `thumbnail_cover`, `publishing`, and `other` with edit-level totals and weekly budget badge.
6. **Creator Profile (`/profile`):** Configure display name, primary goal, weekly production budget hours, and preferred languages.
7. **Settings (`/settings`):** Live `/api/v1/health` database/FFmpeg/disk readout and explicit disabled flags for Sprint 2+ (`Whisper`, `Live API Sync`, `Forecasting`).

## 2. Accessibility & Theme Design

- Dark canvas (`#070b14` / `#0f172a` surfaces) with `color-scheme: dark` and WCAG-compliant contrast.
- Semantic `<header>`, `<nav aria-label="Primary">`, `<main id="main-content">`, skip-to-content link, collapsible desktop/mobile navigation, native `<dialog>` modal (`showModal()`, `autofocus` on Cancel), and semantic `<table>` captions/headers.
- **Automated Axe Audit:** Verified 0 violations across Overview, Project Detail / Video Studio, and Settings pages (`testing-report.md`).

## 3. Application Screenshots (`docs/evidence/checks/sprint-01/screenshots/`)

- `01-overview-empty.png` — Genuine empty onboarding state
- `02-creator-profile.png` — Creator Profile configuration
- `03-content-library.png` — Content Library project list & creation
- `04-project-detail-media-time.png` — Project detail, MP4 metadata, video seek player, and time log table
- `05-overview-populated.png` — Overview populated with live DB metrics (`1` project, `1` video, `0.75h`)
- `06-time-tracker.png` — Production Time Tracker view
- `07-settings-health.png` — Local stack health & disabled future flags
