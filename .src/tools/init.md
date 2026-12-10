# Init

Only for requested setup. From the intended project, bind `REPO_FIELDBOOK_SKILL_ROOT` to the plugin root and run:

```bash
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/init-project-data.sh"
```

Init creates missing [storage](../references/directory-layout.md) and refreshes derived state. It neither supplies project policies nor enables capture. Keep existing content and Git rules. If setup fails, report the failure and any partial output. Doctor and instruction sync are separate actions.
