# Semantic Batch Annotation

`semantic-batch-annotation` is a Codex skill for high-consistency semantic dataset labeling with an agent workflow.

It is designed for tasks where labels depend on intent, multilingual meaning, pragmatic cues, or subtle boundary cases that are easy to drift on when annotation is scaled too early.

## What It Provides

- A two-stage annotation workflow:
  - calibration / semantic alignment
  - production / batch annotation
- A lead-agent and worker-agent operating pattern for parallel labeling
- Run preparation and merge scripts for JSONL datasets
- Review rules for rubric refinement, drift checks, and audit sampling
- Reusable worker prompt templates so batch labeling stays consistent

## Workflow

1. Prepare a run with `scripts/prepare_annotation_run.py`.
2. Label a small calibration seed and review disagreements.
3. Refine `rubric.md` until semantic disagreement is low enough to trust scale.
4. Freeze the rubric and dispatch production batches to worker agents.
5. Merge outputs with `scripts/merge_annotation_run.py`.
6. Audit `needs_review`, zero-label, rare-label, multilingual, and long-prompt rows.

## Repository Layout

```text
.
├── SKILL.md
├── agents/
│   └── openai.yaml
├── references/
│   ├── review-rules.md
│   ├── run-layout.md
│   └── worker-prompts.md
└── scripts/
    ├── merge_annotation_run.py
    └── prepare_annotation_run.py
```

## Install Into Codex

Copy this directory into your Codex skills directory, for example:

```powershell
Copy-Item -Recurse -Force . C:\Users\<you>\.codex\skills\semantic-batch-annotation
```

Then invoke the skill by name when you want Codex to prepare or run a semantic annotation workflow.

## Notes

- JSONL input/output is BOM-tolerant on Windows via `utf-8-sig`.
- The workflow is intentionally conservative: do not scale annotation until calibration disagreement is acceptably low.
- Worker outputs are machine-mergeable JSONL, not free-form prose.
