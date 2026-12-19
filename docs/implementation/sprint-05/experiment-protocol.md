# Rule Recommendations & Experiment Protocol (`TSK-014`, `FR-016`, `FR-017`)

Implemented in `apps/api/app/services/experiment_service.py`.

## 1. Transparent Rule-Based Recommendations (`FR-016`)

Recommendations never inspect ungrounded external text or generate opaque AI scores. Rules inspect real persisted Sprint 2/3 telemetry and saved Cohort comparisons in strict priority order:
1. `RULE_HOOK_INITIAL_SILENCE_GT_400MS`: Triggered if target `HookAnalysis.initial_silence_ms > 400`.
2. `RULE_M1_OPENING_OBS`: Triggered if opening `TechnicalObservation` (`pause` / `black_frame`) occurs within `<= 3000ms`.
3. `RULE_HOOK_LABEL_UNCLASSIFIED_OR_GREETING`: Triggered if `HookAnalysis.hook_label IN ('personal_introduction', 'unclassified')`.
4. `RULE_COHORT_BASELINE_GAP`: Fallback cohort baseline-gap structured hypothesis prompt when technical/hook cues are absent.

## 2. Decision Gating & Cold-Start Manual Experiments

- Creators record `accepted`, `modified`, `rejected`, or `deferred` plus free-text `decision_notes` via `POST /api/v1/recommendations/{id}/decision`.
- Attempting to create an experiment referencing a `proposed`, `rejected`, or `deferred` recommendation fails with `422 DECISION_REQUIRED_BEFORE_EXPERIMENT`.
- **Cold-Start Support:** Creators with zero prior cohort/recommendation history can create manual draft experiments (`recommendation_id = null`) directly on `/experiments`.

## 3. Plan Locking, Adherence vs Acceptance & Confounders (`FR-017`)

- Draft experiments increment `plan_version` on plan updates (`title`, `hypothesis_statement`, `intended_change`).
- Calling `/launch` (or evaluating from draft) freezes `locked_plan_json` and sets `plan_locked_at`. Any post-launch edit attempting to mutate the locked hypothesis/title/change returns `409 PLAN_LOCKED`.
- Execution adherence (`suggestion_implemented: bool`, `actual_changes_made`, `deviations_note`, `linked_publication_ids`) is tracked strictly separately from recommendation acceptance.
- Evaluation preserves immutable outcome versions (`evaluation_version = 1, 2, ...`):
  - Missing follow-up snapshots or baseline -> `awaiting_data` + `verdict = "inconclusive"`.
  - Sample size `< min_evidence_count` -> `verdict = "inconclusive"` (`evidence_strength = "insufficient"`).
  - Blocking confounders (`suggestion_not_implemented`, `topic_shift`, `duration_shift > 15s`, `platform_mismatch`, `insufficient_baseline_cohort`) -> forces `verdict = "inconclusive"` regardless of apparent delta.
  - Only clean evaluations meeting `abs(delta) >= practical_effect_threshold` classify as `supported` or `refuted`, always accompanied by `"Observational pre/post comparison is NOT proof of causation."`.
