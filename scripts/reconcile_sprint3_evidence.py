#!/usr/bin/env python3
"""Reconcile Sprint 3 EVD-004 vs EVD-005 WER/CER calculations, glossary hits, and hook scoring."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
EVD_004_PATH = REPO_ROOT / "docs/evidence/checks/sprint-03/EVD-004-whisper-benchmarks.json"
EVD_005_PATH = REPO_ROOT / "docs/evidence/checks/sprint-03/EVD-005-accuracy-and-hook-evaluation.json"
OUT_PATH = REPO_ROOT / "docs/evidence/checks/sprint-04/EVD-001-sprint3-reconciliation.json"


def norm_bench(text: str) -> str:
    text = unicodedata.normalize("NFC", text.lower())
    text = re.sub(r"[^\w\s\u0900-\u097F]", " ", text)
    return " ".join(text.split())


def norm_eval(text: str) -> str:
    cleaned = re.sub(r"[.,!?;:\"'`()\[\]{}।\-–—]", " ", text.lower())
    return " ".join(cleaned.split())


def lev(a: list[str] | str, b: list[str] | str) -> int:
    dp = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        prev = dp[0]
        dp[0] = i
        for j, cb in enumerate(b, 1):
            cur = dp[j]
            dp[j] = prev if ca == cb else 1 + min(prev, dp[j], dp[j - 1])
            prev = cur
    return dp[-1]


def score_pair(ref: str, hyp: str, norm_fn: Any = None) -> dict[str, Any]:
    r_str = norm_fn(ref) if norm_fn else " ".join(ref.split())
    h_str = norm_fn(hyp) if norm_fn else " ".join(hyp.split())
    rw, hw = r_str.split(), h_str.split()
    w_edits = lev(rw, hw)
    c_edits = lev(r_str, h_str)
    return {
        "ref_tokens": len(rw),
        "hyp_tokens": len(hw),
        "word_edits": w_edits,
        "wer": round(w_edits / len(rw), 4) if rw else None,
        "char_edits": c_edits,
        "cer": round(c_edits / max(1, len(r_str)), 4) if rw else None,
    }


def main() -> None:
    evd4 = json.loads(EVD_004_PATH.read_text(encoding="utf-8"))
    evd5 = json.loads(EVD_005_PATH.read_text(encoding="utf-8"))

    # 1. Reconcile EVD-004 small model EN runs vs EVD-005 EN runs
    en_refs = {
        "SP-EN": "Stop shipping slow Python scripts. Today we benchmark local AI models directly on Apple Silicon hardware.",
        "SP-BGM": "Stop shipping slow Python scripts. Today we benchmark local AI models directly on Apple Silicon hardware.",
        "SP-QUIET": "Quiet speech check on an Apple Silicon microphone.",
        "SP-FAST": "Why did your database query lock during testing? Because an uncommitted read kept holding an exclusive row lock.",
        "SP-MULTISPEAKER": "Three things slowed down my video exports. First, unindexed logs. Second, bloated caches.",
    }
    small_runs = {r["clip_id"]: r for r in evd4["models"]["small"]["clip_runs"]}
    evd4_en_recheck = []
    for cid, ref in en_refs.items():
        r = small_runs[cid]
        evd4_en_recheck.append(
            {
                "clip_id": cid,
                "forced_lang": r["lang_mode"],
                "detected_lang": r["detected_language"],
                "raw": score_pair(ref, r["text"], None),
                "normalized_bench": score_pair(ref, r["text"], norm_bench),
                "normalized_eval": score_pair(ref, r["text"], norm_eval),
                "ref_text": ref,
                "hyp_text": r["text"],
            }
        )

    evd5_recheck = []
    glossary_checks = {
        "EVAL-HINGLISH-AUTO": {
            "prompt": "Technical Hinglish tutorial: PostgreSQL, FFmpeg, ContentIQ Lab",
            "expected_latin_terms_in_ref": ["PostgreSQL", "worker", "FFmpeg", "pipeline", "actually", "works"],
        },
        "EVAL-HINGLISH-EN": {
            "prompt": "Technical Hinglish tutorial: aaj hum dekhenge PostgreSQL worker FFmpeg pipeline",
            "expected_latin_terms_in_ref": ["PostgreSQL", "worker", "FFmpeg", "pipeline", "actually", "works"],
        },
    }
    for row in evd5["speech_evaluations"]:
        g_info = None
        if row["id"] in glossary_checks:
            g = glossary_checks[row["id"]]
            p_low = g["prompt"].lower()
            h_low = row["hypothesis"].lower()
            g_info = {
                "prompt": g["prompt"],
                "terms_present_in_prompt": [t for t in g["expected_latin_terms_in_ref"] if t.lower() in p_low],
                "terms_missing_from_prompt": [t for t in g["expected_latin_terms_in_ref"] if t.lower() not in p_low],
                "terms_recovered_in_hyp": [t for t in g["expected_latin_terms_in_ref"] if t.lower() in h_low],
            }
        evd5_recheck.append(
            {
                "id": row["id"],
                "forced_lang": row["language_mode"],
                "detected_lang": row["detected_language"],
                "raw": score_pair(row["reference"], row["hypothesis"], None),
                "normalized_eval": score_pair(row["reference"], row["hypothesis"], norm_eval),
                "normalized_bench": score_pair(row["reference"], row["hypothesis"], norm_bench),
                "glossary_analysis": g_info,
                "ref_text": row["reference"],
                "hyp_text": row["hypothesis"],
            }
        )

    # Hook matrix reconciliation (strict primary-first vs multi-label recall)
    hk = evd5["hook_rule_evaluation"]
    strict_top1_matches = 0
    for c in hk["cases"]:
        # categories list was sorted alphabetically in predicted; analyze_opening_hook sets hook_label = primary_cats[0]
        # HK-01 ("Why ... fail?"): question rule runs BEFORE problem rule in _classify_opening_text, so hook_label='question'.
        # HK-08 ("Last week ... locked ..."): problem rule runs BEFORE story_opening rule in _classify_opening_text, so hook_label='problem' while expected='story_opening'!
        c_exp = c["expected"]
        in_set = c_exp in c["predicted"]
        c["primary_in_predicted_set"] = in_set
        if len(c["extra_categories"]) == 0 and in_set:
            strict_top1_matches += 1

    out = {
        "evidence_id": "EVD-001 (S4 Reconciliation)",
        "reconciled_sources": [str(EVD_004_PATH.relative_to(REPO_ROOT)), str(EVD_005_PATH.relative_to(REPO_ROOT))],
        "en_wer_reconciliation": {
            "explanation": (
                "EVD-004's five zero-WER English runs used clean Samantha/Daniel utterances without leading silence or split compounds: "
                "SP-MULTISPEAKER used Samantha for 'Three things slowed down my video exports.' then Daniel for 'First, unindexed logs. Second, bloated caches.' "
                "By contrast, EVD-005 EVAL-EN-SIL-PAD fed Daniel alone after 1.5s anullsrc padding on 'Three things slowed down my exports. First, unindexed logs.', "
                "and small decoded 'Three' -> '3' (+1 edit) and 'unindexed' -> 'an indexed' (+2 edits) = 3 edits / 9 normalized tokens = 0.3333 WER."
            ),
            "evd004_small_en": evd4_en_recheck,
            "evd005_all": evd5_recheck,
        },
        "hook_evaluation_reconciliation": {
            "total_cases": hk["total_cases"],
            "any_label_recall": hk["recall"],
            "any_label_tp": hk["true_positives"],
            "extra_multi_label_emissions": hk["false_positives_extra_labels"],
            "single_label_micro_precision_against_single_expected": hk["precision"],
            "single_exact_set_matches": strict_top1_matches,
            "scoring_convention_note": (
                "evaluate_sprint3_accuracy.py had single-label expected values (not full multi-label ground truth). "
                "In HK-01 ('Why did our PostgreSQL worker fail?') and HK-08 ('Last week a crashed job locked our local test database.'), "
                "the analyzer emitted two legitimate labels (question+problem and problem+story_opening). "
                "Rule priority in _classify_opening_text currently checks 'problem' before 'story_opening', so HK-08's primary hook_label is 'problem' while 'story_opening' is present in categories[]. "
                "Full multi-label human-annotated ground truth is unavailable and recorded as a limitation."
            ),
            "cases": hk["cases"],
        },
        "human_clip_validation_status": "PENDING_NO_USER_CLIPS_SUPPLIED",
    }
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {OUT_PATH.name}")


if __name__ == "__main__":
    main()
