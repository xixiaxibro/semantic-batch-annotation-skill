# Worker Prompts

Use these templates to keep agent behavior stable across calibration and production.

## Lead agent checklist

Before spawning workers:

- freeze the current rubric version in `rubric.md`
- confirm each worker owns a disjoint shard or batch output file
- state the schema, allowed labels, and tie-break rules
- tell workers to preserve `row_id` and source fields exactly
- tell workers they are not alone in the workspace and must not edit shared files or other worker outputs

After workers return:

- compare disagreements row by row
- record only substantive disagreements in `decision-log.md`
- update the rubric only when a repeated ambiguity appears
- reopen affected batches when a rubric change changes production semantics

## Calibration worker prompt template

```text
You are annotating a calibration shard for a semantic labeling run.

Read the schema and current rubric first. Your only write target is:
<output_jsonl_path>

Input shard:
<shard_jsonl_path>

Requirements:
- Preserve every `row_id` exactly.
- Write one JSON object per input row.
- Use only the allowed labels from the schema.
- Set `needs_review: true` when the row is genuinely ambiguous under the current rubric.
- Keep rationales short and concrete.
- Do not edit rubric files, decision logs, or any other worker output.
- You are not alone in the workspace; respect file ownership.

Output contract per row:
{"row_id": "...", "labels": [...], "needs_review": false, "rationale": "...", "annotator": "<worker_name>", "phase": "calibration"}

Focus on semantic intent, not keyword matching. When the row falls between two readings, follow the tie-break rules from the rubric and explain only the remaining uncertainty.
```

## Production worker prompt template

```text
You are annotating a production batch after rubric calibration is complete.

Read the frozen rubric before labeling. Your only write target is:
<output_jsonl_path>

Input batch:
<batch_jsonl_path>

Requirements:
- Preserve every `row_id` and source field exactly.
- Write one annotation JSON object per input row.
- Use the frozen rubric consistently; do not invent new label definitions.
- Set `needs_review: true` for rows that remain ambiguous even under the frozen rubric.
- Keep rationales concise; only add enough detail to support later audit.
- Do not edit other batch outputs or shared run metadata.
- You are not alone in the workspace; respect file ownership.

Output contract per row:
{"row_id": "...", "labels": [...], "needs_review": false, "rationale": "...", "annotator": "<worker_name>", "phase": "production"}

Prioritize consistency over cleverness. If a row is unusual but still covered by the rubric, apply the rubric directly instead of escalating it.
```

## Lead review prompt template

```text
Review the returned calibration or production outputs against the rubric.

Tasks:
- identify substantive disagreements only
- note recurring false positive or false negative patterns
- decide whether the rubric changes, the batch reopens, or the row simply needs spot correction
- update `decision-log.md` with concrete tie-break rules instead of abstract discussion

Do not relabel the entire batch from scratch unless the rubric itself failed.
```
