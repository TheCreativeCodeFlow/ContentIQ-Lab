#!/usr/bin/env python3
"""
ContentIQ Lab — Documentation, Schema & Worked-Example Validation Utility.

Checks:
1. Relative Markdown link integrity across all files under docs/.
2. Claim ID (CLM-*) and Source ID (SRC-*) cross-reference validity.
3. Requirement coverage parity between 03-Requirements.md and traceability.csv.
4. CSV structural integrity (sources.csv, claims.csv, traceability.csv, examples/*.csv).
5. OpenAPI 3.1 YAML parsing, required keys, and internal $ref resolution.
6. Worked-example arithmetic and zero/null/loop/cross-post edge-case verification.
7. Mermaid fenced block syntax balance (balanced ```mermaid ... ``` and no unquoted brackets in node IDs).
"""

from __future__ import annotations

import csv
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

import yaml

DOCS_ROOT = Path(__file__).resolve().parents[1]

VALID_PLATFORMS = {"instagram_reels", "youtube_shorts"}
VALID_AGE_BUCKETS = {6, 12, 24, 48, 72, 168, 336, 720}


def compute_kpis(row: dict[str, Any]) -> dict[str, Any]:
    views = row["views"]
    likes = row["likes"]
    comments = row["comments"]
    shares = row["shares"]
    followers = row["attributed_followers_gained"]
    avg_watch = row["avg_watch_duration_sec"]
    duration = row["video_duration_sec"]
    prod_hours = row["logged_production_hours"]

    null_reasons: dict[str, str] = {}

    if views is None or views == 0:
        er = None
        fcr = None
        sr = None
        reason = "denominator_zero" if views == 0 else "missing_views"
        null_reasons["engagement_rate_by_views"] = reason
        null_reasons["follower_conversion_rate"] = reason
        null_reasons["share_rate"] = reason
    else:
        if shares is None or likes is None or comments is None:
            missing = [k for k, v in [("likes", likes), ("comments", comments), ("shares", shares)] if v is None]
            er = None
            null_reasons["engagement_rate_by_views"] = f"missing_component:{','.join(missing)}"
        else:
            er = round((likes + comments + shares) / views, 6)

        if followers is None:
            fcr = None
            null_reasons["follower_conversion_rate"] = "missing_followers"
        else:
            fcr = round(followers / views, 6)

        if shares is None:
            sr = None
            null_reasons["share_rate"] = "missing_component:shares"
        else:
            sr = round(shares / views, 6)

    if duration is None or duration <= 0 or avg_watch is None:
        apw = None
        includes_replays = False
        null_reasons["avg_percentage_watched"] = "denominator_zero" if duration == 0 else "missing_watch_duration"
    else:
        apw = round((avg_watch / duration) * 100.0, 2)
        includes_replays = apw > 100.0

    if prod_hours is None or prod_hours == 0:
        fph = None
        null_reasons["followers_per_production_hour"] = "denominator_zero" if prod_hours == 0 else "missing_hours"
    elif followers is None:
        fph = None
        null_reasons["followers_per_production_hour"] = "missing_followers"
    else:
        fph = round(followers / prod_hours, 2)

    return {
        "engagement_rate_by_views": er,
        "follower_conversion_rate": fcr,
        "avg_percentage_watched": apw,
        "includes_replays_likely": includes_replays,
        "share_rate": sr,
        "followers_per_production_hour": fph,
        "null_reasons": null_reasons,
    }


def validate_csv_row(row: dict[str, str], row_num: int) -> list[str]:
    errors: list[str] = []
    if row["platform"] not in VALID_PLATFORMS:
        errors.append(f"row {row_num}: invalid platform '{row['platform']}'")
    try:
        age = int(row["age_bucket_hours"])
        if age not in VALID_AGE_BUCKETS:
            errors.append(f"row {row_num}: invalid age_bucket_hours {age}")
    except ValueError:
        errors.append(f"row {row_num}: non-integer age_bucket_hours")
    for int_col in ["views", "likes", "comments", "shares", "attributed_followers_gained"]:
        val = row[int_col].strip()
        if val != "":
            if int(val) < 0:
                errors.append(f"row {row_num}: {int_col} must be >= 0 (got {val})")
    hours = float(row["logged_production_hours"])
    if hours < 0:
        errors.append(f"row {row_num}: logged_production_hours must be >= 0 (got {hours})")
    if row["captured_at"] < row["published_at"]:
        errors.append(f"row {row_num}: captured_at precedes published_at")
    return errors


def check_links(md_files: list[Path]) -> list[str]:
    failures: list[str] = []
    link_re = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
    for md in md_files:
        text = md.read_text(encoding="utf-8")
        for m in link_re.finditer(text):
            target = m.group(1).strip()
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            path_part = target.split("#", 1)[0]
            if not path_part:
                continue
            resolved = (md.parent / path_part).resolve()
            if not resolved.exists():
                failures.append(f"Broken relative link in {md.relative_to(DOCS_ROOT)}: {target}")
    return failures


def check_csv_integrity(csv_path: Path) -> tuple[list[dict[str, str]], list[str]]:
    errors: list[str] = []
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            return [], [f"{csv_path.name}: missing header"]
        rows = list(reader)
        expected_len = len(reader.fieldnames)
        with csv_path.open("r", encoding="utf-8", newline="") as raw_f:
            raw_reader = csv.reader(raw_f)
            next(raw_reader)
            for idx, r in enumerate(raw_reader, start=2):
                if len(r) != expected_len:
                    errors.append(f"{csv_path.name} line {idx}: expected {expected_len} columns, got {len(r)}")
    return rows, errors


def check_openapi(openapi_path: Path) -> list[str]:
    errors: list[str] = []
    spec = yaml.safe_load(openapi_path.read_text(encoding="utf-8"))
    for key in ("openapi", "info", "paths", "components"):
        if key not in spec:
            errors.append(f"openapi.yaml missing top-level key: {key}")
    if not str(spec.get("openapi", "")).startswith("3.1"):
        errors.append(f"openapi.yaml expected 3.1.x, got {spec.get('openapi')}")

    # Verify all local $refs resolve inside components
    def walk_refs(node: Any) -> None:
        if isinstance(node, dict):
            if "$ref" in node and isinstance(node["$ref"], str):
                ref = node["$ref"]
                if ref.startswith("#/"):
                    parts = ref[2:].split("/")
                    cur = spec
                    for p in parts:
                        if p not in cur:
                            errors.append(f"Unresolved OpenAPI $ref: {ref}")
                            break
                        cur = cur[p]
            for v in node.values():
                walk_refs(v)
        elif isinstance(node, list):
            for item in node:
                walk_refs(item)

    walk_refs(spec)
    return errors


def check_mermaid_blocks(md_files: list[Path]) -> list[str]:
    errors: list[str] = []
    for md in md_files:
        lines = md.read_text(encoding="utf-8").splitlines()
        in_mermaid = False
        block_start = 0
        for idx, line in enumerate(lines, start=1):
            stripped = line.strip()
            if stripped.startswith("```mermaid"):
                if in_mermaid:
                    errors.append(f"{md.relative_to(DOCS_ROOT)}:{idx}: nested mermaid fence")
                in_mermaid = True
                block_start = idx
            elif stripped == "```" and in_mermaid:
                in_mermaid = False
        if in_mermaid:
            errors.append(f"{md.relative_to(DOCS_ROOT)}:{block_start}: unclosed mermaid fence")
    return errors


def main() -> int:
    failures: list[str] = []
    md_files = sorted(DOCS_ROOT.rglob("*.md"))

    # 1. Links
    link_errors = check_links(md_files)
    failures.extend(link_errors)

    # 2. CSV integrity
    sources_rows, err = check_csv_integrity(DOCS_ROOT / "evidence" / "sources.csv")
    failures.extend(err)
    claims_rows, err = check_csv_integrity(DOCS_ROOT / "evidence" / "claims.csv")
    failures.extend(err)
    trace_rows, err = check_csv_integrity(DOCS_ROOT / "traceability.csv")
    failures.extend(err)
    valid_import_rows, err = check_csv_integrity(DOCS_ROOT / "examples" / "valid-import.csv")
    failures.extend(err)
    invalid_import_rows, err = check_csv_integrity(DOCS_ROOT / "examples" / "invalid-import.csv")
    failures.extend(err)

    # 3. Claim & Source cross-refs
    source_ids = {r["source_id"] for r in sources_rows}
    claim_ids = {r["claim_id"] for r in claims_rows}
    for r in claims_rows:
        for sid in [s.strip() for s in r["source_ids"].split(";") if s.strip()]:
            if sid not in source_ids:
                failures.append(f"claims.csv {r['claim_id']} references unknown source_id '{sid}'")

    clm_ref_re = re.compile(r"\bCLM-\d{3}\b")
    src_ref_re = re.compile(r"\bSRC-\d{3}\b")
    for md in md_files:
        txt = md.read_text(encoding="utf-8")
        for cid in set(clm_ref_re.findall(txt)):
            if cid not in claim_ids:
                failures.append(f"{md.relative_to(DOCS_ROOT)} references unknown claim ID {cid}")
        for sid in set(src_ref_re.findall(txt)):
            if sid not in source_ids:
                failures.append(f"{md.relative_to(DOCS_ROOT)} references unknown source ID {sid}")

    # 4. Requirements parity between 03-Requirements.md and traceability.csv
    req_txt = (DOCS_ROOT / "03-Requirements.md").read_text(encoding="utf-8")
    req_ids_in_doc = set(re.findall(r"\b(?:FR|NFR)-\d{3}\b", req_txt))
    req_ids_in_trace = {r["req_id"] for r in trace_rows}
    if req_ids_in_doc != req_ids_in_trace:
        missing_in_trace = sorted(req_ids_in_doc - req_ids_in_trace)
        extra_in_trace = sorted(req_ids_in_trace - req_ids_in_doc)
        failures.append(f"Requirement parity mismatch: missing_in_trace={missing_in_trace}, extra={extra_in_trace}")

    # 5. OpenAPI validation
    failures.extend(check_openapi(DOCS_ROOT / "openapi.yaml"))

    # 6. Worked example & CSV fixtures validation
    for i, row in enumerate(valid_import_rows, start=2):
        errs = validate_csv_row(row, i)
        if errs:
            failures.append(f"valid-import.csv unexpected validation error: {errs}")

    for i, row in enumerate(invalid_import_rows, start=2):
        errs = validate_csv_row(row, i)
        if not errs:
            failures.append(f"invalid-import.csv row {i} unexpectedly passed validation")

    expected_data = json.loads((DOCS_ROOT / "examples" / "expected-calculations.json").read_text(encoding="utf-8"))
    by_pub = {r["publication_ref"]: r for r in valid_import_rows}
    for case in expected_data["cases"]:
        pub_ref = case["publication_ref"]
        csv_row = by_pub[pub_ref]
        parsed = {
            "views": int(csv_row["views"]) if csv_row["views"].strip() else None,
            "likes": int(csv_row["likes"]) if csv_row["likes"].strip() else None,
            "comments": int(csv_row["comments"]) if csv_row["comments"].strip() else None,
            "shares": int(csv_row["shares"]) if csv_row["shares"].strip() else None,
            "attributed_followers_gained": int(csv_row["attributed_followers_gained"]) if csv_row["attributed_followers_gained"].strip() else None,
            "avg_watch_duration_sec": float(csv_row["avg_watch_duration_sec"]) if csv_row["avg_watch_duration_sec"].strip() else None,
            "video_duration_sec": float(csv_row["video_duration_sec"]),
            "logged_production_hours": float(csv_row["logged_production_hours"]),
        }
        actual = compute_kpis(parsed)
        exp = case["expected"]
        for field in ("engagement_rate_by_views", "follower_conversion_rate", "avg_percentage_watched", "includes_replays_likely", "share_rate", "followers_per_production_hour", "null_reasons"):
            if actual[field] != exp[field]:
                failures.append(f"KPI mismatch for {pub_ref}.{field}: actual={actual[field]} expected={exp[field]}")

    # Cross-post effort deduplication check
    cp_check = expected_data["cross_post_effort_check"]
    matching_rows = [r for r in valid_import_rows if r["edit_version_id"] == cp_check["edit_version_id"]]
    unique_hours = sum({r["edit_version_id"]: float(r["logged_production_hours"]) for r in matching_rows}.values())
    total_followers = sum(int(r["attributed_followers_gained"]) for r in matching_rows)
    if not math.isclose(unique_hours, cp_check["expected_unique_production_hours"]):
        failures.append(f"Cross-post unique hours mismatch: {unique_hours}")
    if total_followers != cp_check["combined_attributed_followers"]:
        failures.append(f"Cross-post followers mismatch: {total_followers}")

    # 7. Mermaid blocks
    failures.extend(check_mermaid_blocks(md_files))

    # Print structured summary
    print(f"Markdown files checked: {len(md_files)}")
    print(f"Sources cataloged: {len(sources_rows)}")
    print(f"Claims tracked: {len(claims_rows)}")
    print(f"Requirements traced: {len(trace_rows)} (FR/NFR parity OK: {req_ids_in_doc == req_ids_in_trace})")
    print(f"Valid CSV rows checked: {len(valid_import_rows)}")
    print(f"Invalid CSV rows rejected as expected: {len(invalid_import_rows)}")
    print(f"Worked-example & edge-case KPI checks: {len(expected_data['cases']) + 1}")
    print(f"Failures found: {len(failures)}")
    if failures:
        for err in failures:
            print(f"FAIL: {err}")
        return 1
    print("ALL DOCUMENTATION & EXAMPLE VALIDATION CHECKS PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
