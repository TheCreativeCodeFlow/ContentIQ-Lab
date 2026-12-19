# Explainable Opening Hook Diagnostics (`TSK-010`, `FR-010`)

**Backend:** [`apps/api/app/services/hook_analyzer.py`](../../../apps/api/app/services/hook_analyzer.py)  
**Frontend:** [`apps/web/src/components/HookDiagnosticsPanel.tsx`](../../../apps/web/src/components/HookDiagnosticsPanel.tsx)

---

## 1. Deterministic Rules & Multi-Window Analysis

- Evaluates **`0–3s`**, **`0–5s`**, and **`0–10s`** windows using edited transcript segments combined with M1 `technical_observations` (`initial_silence_ms` from `silencedetect`, `scene_cut` counts).
- Supports multi-label classification across 9 categories (`question`, `problem`, `result`, `curiosity`, `challenge`, `educational_introduction`, `personal_introduction`, `story_opening`, and `unclassified` fallback when no rule fires or transcript is absent).
- Flags `has_timing_uncertainty = true` whenever a segment overlaps the `3000ms` boundary without word-level timestamps instead of pretending every word fell inside `0–3s`.
- Detects greeting prefixes before the main subject (`has_greeting_prefix`), numerical openings, and repeated opening phrases.
- Every suggestion cites `observed_behaviour`, `timestamp_ms`, `supporting_text`, `rule_used`, `evidence_limitation`, and an editable template grounded strictly in existing transcript facts—with zero fabricated viral scores, retention predictions, or follower guarantees.
