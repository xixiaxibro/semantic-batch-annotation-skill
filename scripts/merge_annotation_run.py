from __future__ import annotations

import argparse
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    # Accept UTF-8 with BOM because worker outputs may be produced on Windows.
    with path.open("r", encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def dump_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def combo(labels: Any) -> str:
    if not isinstance(labels, list) or not labels:
        return "NONE"
    return ";".join(str(x) for x in labels)


def stratified_audit_sample(
    rows: list[dict[str, Any]],
    sample_size: int,
    *,
    rng: random.Random,
) -> list[dict[str, Any]]:
    if sample_size <= 0 or not rows:
        return []
    if sample_size >= len(rows):
        return list(rows)

    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        key_parts = [combo(row.get("labels", []))]
        if row.get("needs_review"):
            key_parts.append("NEEDS_REVIEW")
        buckets["|".join(key_parts)].append(row)

    sample: list[dict[str, Any]] = []
    remaining = sample_size

    for key in sorted(buckets):
        bucket = buckets[key]
        take = max(1, round(sample_size * len(bucket) / len(rows)))
        take = min(take, len(bucket), remaining)
        if take > 0:
            sample.extend(rng.sample(bucket, take))
            remaining -= take

    if remaining > 0:
        chosen = {row["row_id"] for row in sample}
        leftovers = [row for row in rows if row["row_id"] not in chosen]
        sample.extend(rng.sample(leftovers, min(remaining, len(leftovers))))

    return sample[:sample_size]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Merge semantic annotation batch outputs and build an audit sample.",
    )
    parser.add_argument("--run-dir", required=True, help="Annotation run directory.")
    parser.add_argument(
        "--outputs-dir",
        default="outputs",
        help="Directory under run-dir containing worker JSONL outputs.",
    )
    parser.add_argument("--audit-size", type=int, help="Final audit sample size. Defaults to manifest or 20.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed.")
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    outputs_dir = run_dir / args.outputs_dir
    merged_dir = run_dir / "merged"
    manifest_path = run_dir / "manifest.json"
    normalized_path = run_dir / "normalized.jsonl"

    manifest = {}
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    source_rows = load_jsonl(normalized_path)
    source_by_id = {row["row_id"]: row for row in source_rows}

    worker_files = sorted(outputs_dir.glob("*.jsonl"))
    annotations: dict[str, dict[str, Any]] = {}
    duplicates: list[str] = []
    missing_source_ids: list[str] = []

    for path in worker_files:
        for row in load_jsonl(path):
            row_id = row.get("row_id")
            if not row_id:
                raise ValueError(f"Missing row_id in {path}")
            if row_id not in source_by_id:
                missing_source_ids.append(str(row_id))
                continue
            if row_id in annotations:
                duplicates.append(str(row_id))
            annotations[str(row_id)] = row

    merged_rows: list[dict[str, Any]] = []
    missing_annotations: list[str] = []
    label_counter: Counter[str] = Counter()
    combo_counter: Counter[str] = Counter()
    review_counter = 0

    for source in source_rows:
        row_id = source["row_id"]
        if row_id not in annotations:
            missing_annotations.append(row_id)
            continue
        merged = dict(source)
        ann = annotations[row_id]
        merged["labels"] = ann.get("labels", [])
        merged["needs_review"] = bool(ann.get("needs_review", False))
        merged["annotation_rationale"] = ann.get("rationale", "")
        merged["annotator"] = ann.get("annotator", "")
        merged["annotation_phase"] = ann.get("phase", "")
        if "confidence_band" in ann:
            merged["confidence_band"] = ann["confidence_band"]
        if "notes" in ann:
            merged["annotation_notes"] = ann["notes"]
        merged_rows.append(merged)

        if merged["needs_review"]:
            review_counter += 1
        for label in merged["labels"]:
            label_counter[str(label)] += 1
        combo_counter[combo(merged["labels"])] += 1

    audit_size = args.audit_size or manifest.get("audit_size") or max(20, math.ceil(0.05 * len(merged_rows)))
    audit_rows = stratified_audit_sample(merged_rows, audit_size, rng=random.Random(args.seed))

    dump_jsonl(merged_dir / "annotations.merged.jsonl", merged_rows)
    dump_jsonl(merged_dir / "audit_sample.jsonl", audit_rows)

    summary = {
        "run_dir": str(run_dir),
        "worker_files": [str(path.relative_to(run_dir)) for path in worker_files],
        "source_rows": len(source_rows),
        "merged_rows": len(merged_rows),
        "missing_annotations": len(missing_annotations),
        "missing_annotation_row_ids": missing_annotations[:100],
        "duplicate_annotation_row_ids": duplicates[:100],
        "missing_source_row_ids": missing_source_ids[:100],
        "needs_review_rows": review_counter,
        "label_counts": dict(label_counter),
        "label_combo_counts": dict(combo_counter.most_common()),
        "audit_size": len(audit_rows),
    }

    with (merged_dir / "merge_summary.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
