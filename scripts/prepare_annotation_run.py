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
    # Accept UTF-8 with BOM because Windows-authored JSONL may include it.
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


def label_combo(row: dict[str, Any], label_field: str | None) -> str:
    if not label_field:
        return "UNLABELED"
    labels = row.get(label_field, [])
    if not isinstance(labels, list) or not labels:
        return "NONE"
    return ";".join(str(x) for x in labels)


def stratified_sample(
    rows: list[dict[str, Any]],
    sample_size: int,
    *,
    label_field: str | None,
    rng: random.Random,
) -> list[dict[str, Any]]:
    if sample_size <= 0 or not rows:
        return []
    if sample_size >= len(rows):
        return list(rows)

    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        buckets[label_combo(row, label_field)].append(row)

    sample: list[dict[str, Any]] = []
    remaining = sample_size
    keys = sorted(buckets)

    for key in keys:
        bucket = buckets[key]
        take = max(1, round(sample_size * len(bucket) / len(rows)))
        take = min(take, len(bucket), remaining)
        if take > 0:
            sample.extend(rng.sample(bucket, take))
            remaining -= take

    if remaining > 0:
        already = {row["row_id"] for row in sample}
        leftovers = [row for row in rows if row["row_id"] not in already]
        sample.extend(rng.sample(leftovers, min(remaining, len(leftovers))))

    return sample[:sample_size]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Prepare a semantic annotation run by normalizing rows, sampling calibration rows, and creating production batches.",
    )
    parser.add_argument("--input", required=True, help="Input JSONL dataset.")
    parser.add_argument("--output-dir", required=True, help="Run directory to create.")
    parser.add_argument("--text-field", default="text", help="Primary text field for annotation.")
    parser.add_argument("--id-field", help="Existing stable ID field. Defaults to generated row IDs.")
    parser.add_argument(
        "--existing-label-field",
        help="Optional label field used only for stratified calibration sampling.",
    )
    parser.add_argument("--calibration-size", type=int, default=24, help="Number of calibration rows.")
    parser.add_argument("--batch-size", type=int, default=30, help="Production batch size.")
    parser.add_argument("--audit-size", type=int, default=20, help="Target final audit sample size.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed.")
    args = parser.parse_args()

    input_path = Path(args.input)
    run_dir = Path(args.output_dir)
    rng = random.Random(args.seed)

    raw_rows = load_jsonl(input_path)
    normalized: list[dict[str, Any]] = []

    for idx, row in enumerate(raw_rows, start=1):
        item = dict(row)
        if args.id_field and item.get(args.id_field) is not None:
            item["row_id"] = str(item[args.id_field])
        else:
            item["row_id"] = f"row-{idx:06d}"
        normalized.append(item)

    row_ids = [row["row_id"] for row in normalized]
    if len(set(row_ids)) != len(row_ids):
        raise ValueError("Duplicate row_id values detected after normalization.")

    run_dir.mkdir(parents=True, exist_ok=True)
    dump_jsonl(run_dir / "source.jsonl", raw_rows)
    dump_jsonl(run_dir / "normalized.jsonl", normalized)

    calibration_rows = stratified_sample(
        normalized,
        args.calibration_size,
        label_field=args.existing_label_field,
        rng=rng,
    )
    calibration_ids = {row["row_id"] for row in calibration_rows}
    production_rows = [row for row in normalized if row["row_id"] not in calibration_ids]

    dump_jsonl(run_dir / "calibration" / "seed.jsonl", calibration_rows)

    batches_dir = run_dir / "batches"
    batches_dir.mkdir(parents=True, exist_ok=True)

    batch_paths: list[str] = []
    for batch_idx in range(0, len(production_rows), args.batch_size):
        chunk = production_rows[batch_idx : batch_idx + args.batch_size]
        path = batches_dir / f"batch_{batch_idx // args.batch_size + 1:04d}.jsonl"
        dump_jsonl(path, chunk)
        batch_paths.append(str(path.relative_to(run_dir)))

    rubric_path = run_dir / "rubric.md"
    if not rubric_path.exists():
        rubric_path.write_text(
            "# Rubric\n\n- Define labels.\n- Add positive cues.\n- Add non-examples.\n- Add tie-break rules.\n",
            encoding="utf-8",
        )

    decision_log_path = run_dir / "decision-log.md"
    if not decision_log_path.exists():
        decision_log_path.write_text(
            "# Decision Log\n\nRecord calibration disagreements, rubric changes, and reopened batches here.\n",
            encoding="utf-8",
        )

    combo_counter = Counter(
        label_combo(row, args.existing_label_field) for row in normalized
    )

    manifest = {
        "input": str(input_path),
        "output_dir": str(run_dir),
        "text_field": args.text_field,
        "id_field": args.id_field,
        "existing_label_field": args.existing_label_field,
        "rows_total": len(normalized),
        "calibration_rows": len(calibration_rows),
        "production_rows": len(production_rows),
        "batch_size": args.batch_size,
        "batch_count": len(batch_paths),
        "audit_size": args.audit_size,
        "seed": args.seed,
        "batch_paths": batch_paths,
        "calibration_row_ids": sorted(calibration_ids),
        "existing_label_combo_counts": dict(combo_counter),
        "suggested_parallel_workers": min(4, max(2, math.ceil(len(batch_paths) / 4))) if batch_paths else 0,
    }

    with (run_dir / "manifest.json").open("w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
