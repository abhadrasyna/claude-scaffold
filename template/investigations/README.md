# investigations/

One folder for each case or campaign. The scaffold ships this folder empty. Each team member creates their own investigations.

## Create a case

```
python scripts/dev/scaffold_investigation.py <case-id> [--title "Human-readable title"]
```

The command creates `investigations/<case-id>/{docs,scripts,tests}` and a stub case doc. Read `docs/guides/project-taxonomy.md` first.

## Rules

- The case doc `docs/<case-id>-notes.md` is the deliverable. It has an **Inputs used** block.
- Raw inputs live in the gitignored root `data/<case-id>/<source>/`, never in this folder.
- Queries that many cases use live in `queries/`, not here.
- **Promote to knowledge.** Before you close a case, move each finding that is reusable beyond this case to `knowledge/<topic>.md`, and add one line to `knowledge/README.md`. The case doc keeps the
  evidence. `knowledge/` keeps the lesson.
- After the promotion, delete the raw `data/<case-id>/` of a bounded case.
