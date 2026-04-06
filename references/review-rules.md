# Review Rules

## Calibration stop rules

Stop calibration and enter production only when:

- the last review round did not introduce a new label definition,
- the latest disagreement set is small and explainable,
- all persistent disagreements have explicit tie-break rules,
- the lead agent believes a fresh worker would apply the rubric consistently.

Use this practical rule of thumb:

- `<= 10%` substantive disagreement on the latest reviewed shard: good enough to scale
- `10-15%`: proceed only if disagreements are low-impact and fully explained
- `> 15%`: revise the rubric and run another small round

## What counts as substantive disagreement

Count disagreement as substantive when:

- label presence differs,
- one annotator marks `needs_review` and another does not,
- a rare or high-risk label is added or removed,
- the disagreement changes downstream severity or routing.

Do not count wording differences in short rationales as substantive if labels match.

## Production audit heuristics

Audit at least one sample from each of these buckets:

- zero-label rows
- rare-label rows
- multi-label rows
- rows with `needs_review: true`
- multilingual rows
- longest prompts

If the dataset is large, oversample:

- rare labels,
- label combinations that only appear in a few batches,
- workers whose label rates drift from the pack.

## Drift checks

After every few batches, compare:

- label rates by worker
- zero-label rates by worker
- `needs_review` rate by worker
- average labels per row by worker

Investigate drift when one worker differs sharply from the rest without a clear data reason.

## Reopen policy

Reopen a completed batch when:

- a rubric change affects rows already labeled,
- audit reveals repeated false positives or false negatives,
- merge shows duplicate or missing `row_id` values,
- one worker systematically deviates from the agreed rubric.

Patch individual rows only when the issue is clearly isolated.
