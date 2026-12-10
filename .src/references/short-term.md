# Entry conventions

New entries start as drafts in `short-term/` unless the user requested direct long-term placement. Choose the relevant category only:

| Category | Purpose |
|---|---|
| [knowledge](knowledge.md) | Observed fact, failure condition or verification method |
| [decisions](decisions.md) | Project choice and trade-offs |
| [maxims](maxims.md) | Explicitly adopted constraint |
| [pipelines](pipelines.md) | Repeatable project procedure |

Use frontmatter with a unique lowercase alphanumeric or hyphenated `id`, singular `type`, descriptive `title`, `status` (draft, active or archived), ISO dates `created` and `updated`, and a list of `tags`. Check uniqueness across both layers.

Link an original by its unique category path without the extension, e.g. `[[knowledge/retry/content]]`. The graph keeps physical paths. When two layers share a logical path, use a store-root path such as `[[/knowledge/retry/content]]` or an exact relative link from the referring file and recheck it after a move. Do not invent a connection just to populate the graph.

A draft created at least seven UTC calendar days ago is due for review. The reminder excludes the exact tag `seed`. Age changes neither visibility nor validity. Only [requested refinement](../tools/refine.md) can promote, merge or remove entries.
