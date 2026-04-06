---
name: semantic-batch-annotation
description: Agent-orchestrated semantic dataset annotation with a calibration phase, rubric refinement, batch labeling, and post-merge auditing. Use when Codex needs to label JSONL datasets consistently across many rows, especially for nuanced semantic or multi-label tasks where a small reviewed batch should be used to stabilize label semantics before full-scale annotation.
---

# Semantic Batch Annotation

## Overview

Run semantic annotation in two phases:

- Calibration: align the label rubric through small reviewed batches before scale.
- Production: annotate the full dataset in stable batches, merge outputs, and audit for drift.

Use this skill when labels depend on intent, pragmatic meaning, multilingual interpretation, or boundary-sensitive semantics. Do not start large-scale annotation until calibration disagreement is low and the rubric is frozen.

## Workflow Decision Tree

- If the dataset is unlabeled or weakly labeled and the semantic boundary is still fuzzy, start with calibration.
- If a stable rubric already exists and only throughput is needed, prepare batches and go straight to production.
- If batch outputs already exist, skip annotation and run merge plus audit.
- If audit reveals systematic disagreement, reopen the rubric and re-annotate the affected batches instead of patching rows ad hoc.

## Phase 0: Prepare the Run

1. Create a dedicated run directory under the workspace.
2. Normalize the dataset and assign stable `row_id` values.
3. Carve out a calibration seed set and production batches with:
   `scripts/prepare_annotation_run.py`
4. Read [run-layout.md](./references/run-layout.md) before launching workers.
5. Use [worker-prompts.md](./references/worker-prompts.md) to keep calibration and production worker instructions consistent.

Recommended defaults:

- Calibration seed: `24-36` rows total
- Calibration shard size: `8-12` rows per worker
- Production batch size: `25-40` rows per worker
- Long prompts or multilingual/legal/medical text: reduce to `15-25` rows per worker
- Final audit sample: `5-10%` of rows, minimum `20`

Do not choose batch sizes by file count alone. Use smaller batches when:

- prompts are long,
- labels are subtle,
- many rows are multilingual,
- the rubric is newly introduced,
- or audit cost will be high if the batch is wrong.

## Phase 1: Semantic Calibration

1. Read the user-provided schema and draft an explicit rubric in `rubric.md`.
2. Label `6-10` rows locally first to surface obvious edge cases before delegation.
3. Launch `2-3` worker agents on disjoint calibration shards.
4. Give every worker the same schema and current rubric, but not other workers' labels.
5. Require each worker to write batch outputs in the annotation JSONL contract from [run-layout.md](./references/run-layout.md).
6. Compare worker outputs row by row and log disagreements in `decision-log.md`.
7. Refine the rubric only from observed disagreements, not from abstract theorizing.
8. Repeat for `1-2` additional small rounds if disagreement remains high.

Recommended agent pattern:

- The lead agent labels the first `6-10` rows locally before spawning any workers.
- Use `2-3` worker agents with disjoint shard files and explicit file ownership.
- Tell workers they are not alone in the workspace and must not edit other shards or shared rubric files.
- Reuse the calibration worker prompt from [worker-prompts.md](./references/worker-prompts.md) instead of improvising instructions every round.

Freeze the rubric when all of the following are true:

- no label definitions changed in the latest round,
- no unresolved boundary case blocks production,
- disagreement on the latest review shard is low enough to trust batch execution,
- the decision log explains recurring edge cases in concrete terms.

Practical threshold:

- If more than `10-15%` of reviewed rows still trigger substantive disagreement, do not start full annotation.
- Re-scope labels or tighten the rubric instead.

## Phase 2: Production Annotation

1. Lock `rubric.md` for the production pass.
2. Assign workers disjoint batch files from `batches/`.
3. Tell every worker they own only their assigned batch output file and must not edit other batches.
4. Require workers to preserve `row_id` and source fields exactly.
5. Require workers to add concise rationale only when it helps future audit; do not bloat every row.
6. Require workers to set `needs_review: true` on ambiguous rows instead of silently guessing.
7. Keep the lead agent focused on throughput, drift detection, and spot review, not redoing batch work.

Recommended orchestration:

- Default to `2` workers in parallel.
- Increase to `3-4` workers only when the rubric is stable and each worker's write scope is cleanly separated.
- After every `3-5` completed batches, sample one finished batch for lead review before releasing more work.
- Reuse the production worker prompt from [worker-prompts.md](./references/worker-prompts.md) so label instructions stay stable across batches.

## Phase 3: Merge and Audit

1. Merge outputs with:
   `scripts/merge_annotation_run.py`
2. Inspect the merge summary before trusting the output.
3. Audit at least:
   - all rows marked `needs_review`,
   - a stratified sample across label combinations,
   - zero-label rows,
   - rare-label rows,
   - long or multilingual rows.
4. If a pattern of mistakes repeats, reopen the affected batches instead of patching isolated rows.

Read [review-rules.md](./references/review-rules.md) when planning the audit.

## Output Rules

- Keep source rows immutable except for annotation fields.
- Preserve row order whenever possible.
- Prefer JSONL over prose summaries for worker output.
- Add machine-mergeable fields, not free-form paragraphs.
- Do not change the rubric mid-production without documenting the reason and impacted batches.

## Minimal Worker Contract

For each annotated row, write a JSON object containing:

- `row_id`
- `labels`
- `needs_review`
- `rationale`
- `annotator`
- `phase`

Only include extra fields when the user explicitly needs them.

## Failure Modes to Watch

- Keyword-triggered overlabeling such as treating generic `recommendations` as recommendation poisoning.
- Underlabeling multilingual rows because the worker falls back to surface patterns.
- Drifting definitions across workers when the rubric is not frozen.
- Mixing calibration labels with production labels without marking the phase.
- Letting unresolved edge cases accumulate until the final merge.

## Resources

- Use `scripts/prepare_annotation_run.py` to normalize rows, create calibration seeds, and split production batches.
- Use `scripts/merge_annotation_run.py` to merge worker outputs, compute label summaries, and build an audit sample.
- Read [run-layout.md](./references/run-layout.md) for workspace layout and JSONL field contracts.
- Read [review-rules.md](./references/review-rules.md) for calibration stop rules, audit heuristics, and drift checks.
- Read [worker-prompts.md](./references/worker-prompts.md) for lead-agent, calibration-worker, and production-worker prompt templates.
