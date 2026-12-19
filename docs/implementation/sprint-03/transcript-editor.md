# Transcript Editor Workspace (`TSK-009`)

**Component:** [`apps/web/src/components/TranscriptWorkspace.tsx`](../../../apps/web/src/components/TranscriptWorkspace.tsx)  
**Integration:** [`apps/web/src/app/projects/[id]/page.tsx`](../../../apps/web/src/app/projects/[id]/page.tsx)

---

## 1. Capabilities

- Language (`auto`, `en`, `hi`), model (`small`, `base`, `tiny`), and Hinglish glossary prompt controls with explicit honest disclosure regarding lack of a native Hinglish Whisper flag.
- Live polled transcription progress (`extracting_audio`, `transcribing`, `persisting`), `Cancel` control, and `Retry` action on cancelled/failed runs.
- Timestamped segment cards featuring active-playback highlighting (`currentTimeSec`), click-to-seek (`onSeekToSeconds`), live keyword search, Unicode script badges (`latin`, `devanagari`, `mixed`, `unknown`), inline editing with dirty/unsaved-edit detection + `beforeunload` browser guard, optimistic revision conflict errors (`409 REVISION_CONFLICT`), and read-only `Raw ASR` diff toggle.
- Immutable revision drawer with 1-click non-destructive restore, `Mark Reviewed`, clipboard copy, `Reanalyse Corrected Content` banner when edits invalidate downstream metrics, and `TXT` / `SRT` / `WebVTT` downloads.
