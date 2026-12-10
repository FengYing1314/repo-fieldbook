# Directory Layout

RepoFieldbook separates client-installed system code from project-owned data.

## Two anchor points

- **System root** (source checkout or installed plugin snapshot): shared `.src/` and client entry points
- **Project data** (`<project>/.repo-fieldbook/`): independent per project and can be version-controlled

Paths below show the default layout. See [Migrate](../tools/migrate.md) for explicit data and state destinations.

## Layout

```text
repo-fieldbook/                     # Source checkout / packaged plugin root
├── .codex-plugin/plugin.json       #   Codex native manifest
├── hooks/hooks.json                #   Codex native lifecycle hooks
├── skills/
│   ├── repo-fieldbook/             #   Codex seven-tool router
│   └── repo-fieldbook-recall/      #   Codex recall workflow
├── SKILL.md                        #   Claude/general static routing entry
├── .src/                           #   System scripts, templates, specs (tracked)
│   ├── core/
│   ├── scripts/
│   │   └── check-repository.sh     #   Repository validation entry
│   ├── tests/
│   │   ├── support.py             #   Shared isolated test fixtures
│   │   ├── fixtures/              #   Paired client Hook payloads
│   │   └── test_*.py              #   Contract and safety checks
│   ├── templates/
│   │   ├── agents/
│   │   ├── knowledge/
│   │   ├── maxims/
│   │   └── pipelines/
│   ├── references/
│   └── tools/
├── agents/                         #   Root Skill UI metadata
└── docs/maintaining.md             #   Repository maintenance and local rebuilds

repo-fieldbook/.codex/skills/       # Repository-only maintenance skill
└── repo-fieldbook-sync-to-main/
    ├── SKILL.md
    └── agents/
        └── openai.yaml

<project>/.repo-fieldbook/          # Project-level data
├── maxims/                         #   Engineering maxims (long-term)
├── decisions/                      #   Architecture decisions (long-term)
├── knowledge/                      #   Cached exploration results (long-term)
├── pipelines/                      #   Reusable workflows (long-term)
├── short-term/                     #   Staging area for new conclusions (mirrors long-term structure)
│   ├── maxims/
│   ├── decisions/
│   ├── knowledge/
│   └── pipelines/
├── state.md                        #   Generated lifecycle summary + graph reference
├── .gitignore                      #   Only ignores .state/
└── .state/                         #   Runtime artifacts (gitignored)

<project>/.claude/agents/           # Claude Code custom agents (seeded from templates on init)
└── repo-fieldbook-recall.md        #   Optional Claude knowledge retrieval agent
```

## Notes

- `.src/` is the only implementation source; root and Codex skills are thin client adapters
- The upgrade command requires a clean source checkout and uses `git pull --ff-only`; local development and rebuilds follow the [maintainer guide](../../docs/maintaining.md). Installed Codex snapshots are reinstalled from their source marketplace
- `.src/scripts/check-repository.sh` is the repository validation entry; `.src/tests/support.py` supplies isolated fixtures shared by the contract tests
- Repository-maintenance Skills live under `.codex/skills/`. Defaults installed into user projects live under `.src/templates/`
- The tracked `SKILL.md` declares the Skill interface
- The generated `state.md` summarizes the lifecycle. Its Graph section points to `.state/repo-fieldbook-user-data-graph.md` in the same data directory. Refresh occurs only through authorized lifecycle maintenance or factual capture
- `maxims/decisions/knowledge/pipelines` are long-term user data, created locally after initialization
- `short-term/` is the staging area for new conclusions; it mirrors the long-term directory structure and uses `created` + 7-day TTL reminders for triage
- `.state/` lives inside the active data directory and stores Doctor reports, migration backups, session markers, and generated graphs
- `maintain-project-state.sh` atomically replaces `state.md` only when content changes and serializes concurrent Hook updates
- `generate-user-data-graph.sh` and `doctor` output the graph to `.state/repo-fieldbook-user-data-graph.md` inside the active data directory by default
- Resolve the system root from `.src/manifest.json`; the upgrade command additionally validates the complete RepoFieldbook Git checkout
- Claude init can seed `.src/templates/agents/*.md` into `<project>/.claude/agents/`; Codex uses the packaged `skills/repo-fieldbook-recall` and never creates Claude client files
- `init` seeds `.src/templates/pipelines/run-when-*.md` into `pipelines/` in the active data directory
