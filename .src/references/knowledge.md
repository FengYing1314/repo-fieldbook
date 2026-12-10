# Knowledge

Record one verifiable observation per `knowledge/<topic>/content.md`. Automatic capture always uses the `short-term/` layer. Make the symptom searchable in the user's language and include a stable technical identifier. Prefer a discriminating check over a file list.

Example of a draft, with fictional evidence:

```markdown
---
id: worker-retry-duplicate
type: knowledge
title: A timeout can deliver the same import twice
status: draft
created: 2026-01-20
updated: 2026-01-20
tags: [import, retry]
---

## Summary
A timeout after commit can repeat the import even with a single worker.

## Source
Worker.commit in src/worker.py and test_retry_after_commit in tests/test_worker.py at abc1234.

## Content
The retry reused the request ID. Reducing concurrency still reproduced the duplicate.
The regression test drops the acknowledgement after commit and expects one row for that ID.

## When to Use
Investigating duplicate rows after a lost response on the queued import path.

## Invalidation Conditions
Recheck after changing request IDs, retry ownership or transaction boundaries.
```

Use actual dates and project-relative evidence. Distinguish what was observed from its suspected cause. Include a rejected alternative only if tested. If another record matters, link its original file, for example `[[knowledge/worker-retry-duplicate/content]]` when unique, or a relative Markdown link for an ambiguous target. Optional attachments belong in `source/`.
