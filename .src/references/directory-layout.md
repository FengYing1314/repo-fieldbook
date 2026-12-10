# Project storage

The plugin supplies the Skill, specifications and maintenance tools. Knowledge belongs to the owning checkout. Its default store is `.repo-fieldbook/`.

- `knowledge/`, `decisions/`, `maxims/` and `pipelines/` contain project originals. [Drafts](short-term.md) mirror the four categories under `short-term/`.
- `state.md` is a generated overview. `.state/` holds the graph, reports, locks and local health marker. A new store ignores both derived paths and starts without project opinions.
- Existing ignore rules are preserved. Ignored files are local. Only deliberately versioned originals travel with Git. Never change sharing or staging during recall or automatic capture.
