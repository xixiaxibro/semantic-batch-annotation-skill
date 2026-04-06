# Run Layout

Use this layout for every annotation run:

```text
run/
  source.jsonl
  normalized.jsonl
  manifest.json
  rubric.md
  decision-log.md
  calibration/
    seed.jsonl
    round-01/
      shard-01.jsonl
      shard-02.jsonl
      review.md
  batches/
    batch_0001.jsonl
    batch_0002.jsonl
  outputs/
    batch_0001.annotations.jsonl
    batch_0002.annotations.jsonl
  merged/
    annotations.merged.jsonl
    audit_sample.jsonl
    merge_summary.json
```

## Source row contract

`normalized.jsonl` should preserve original fields and add a stable `row_id`.

Recommended normalized fields:

- `row_id`: stable unique ID for merge
- source fields from the original dataset
- optional metadata fields such as `source_split`, `language_hint`, or `existing_labels`

## Worker output contract

Every worker output row should be a single JSON object:

```json
{
  "row_id": "row-000123",
  "labels": ["AUTHORITY", "SUMMARIZE"],
  "needs_review": false,
  "rationale": "Trusted-source framing plus explicit summarize request.",
  "annotator": "worker-1",
  "phase": "production"
}
```

Required fields:

- `row_id`
- `labels`
- `needs_review`
- `annotator`
- `phase`

Optional fields:

- `rationale`
- `confidence_band`
- `notes`

## File ownership

- The lead agent owns `rubric.md`, `decision-log.md`, `manifest.json`, and final merge artifacts.
- Each worker owns only its assigned `outputs/batch_XXXX.annotations.jsonl`.
- Workers should not modify source batch files or other workers' outputs.

## Rubric file contents

`rubric.md` should stay concise and operational:

- label definitions
- positive cues
- non-examples
- borderline cases
- tie-break rules
- language-specific notes only when needed

Avoid turning the rubric into a long essay. Keep it executable.
