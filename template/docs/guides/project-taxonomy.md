# Project taxonomy

Use this guide before you create a new top-level work folder. It names the four categories of work, the folder skeleton of each one, and the rules for the investigation folders.

## Categories

**Pipeline** — recurring, scheduled data collection or reporting. It has no open question and no case document to write. If there is no live question and no mandatory case doc, it is a pipeline.

**Investigation** — a case or a campaign that answers a live question. It has an open question and mandatory documents. A bounded case closes. A recurring campaign keeps dated outputs.

**Tool** — reusable software with its own interface, kept alive for many callers. If the output needs a stable interface that other work calls, and you expect more enhancement, it is a tool.

**Experiment** — a short probe that answers one narrow question. The team throws it away or absorbs it after it proves or disproves the point. An experiment starts in `scratch/`.

## Folder skeleton per category

| Category | Required files | Notes |
|---|---|---|
| Pipeline | `scripts/`, `tests/`, `README.md` that names the schedule or trigger | No case docs. `scripts/` stays thin over the shared code of `src/lib/`. |
| Investigation | `investigations/<slug>/` with `docs/`, `scripts/`, `tests/` | Rule A and Rule B below apply. Queries that many cases use stay in the root `queries/`. |
| Tool | `src/`, `tests/`, `README.md` | A software interface, not a case folder. It imports the shared modules of `src/lib/`. |
| Experiment | Starts in `scratch/`. It earns `experiments/<slug>/` later. | It never starts as a top-level folder. |

**Rule A: no double wrap.** The `docs/` and `scripts/` of an investigation live directly under `investigations/<slug>/`. Never create `investigations/<slug>/investigations/`. Raw inputs live in the
root `data/`, not in the investigation folder.

**Rule B: campaign slug, flat case docs.** A campaign slug is created once and keeps flat case docs with an ID prefix. A standalone case lives directly as `investigations/<case-id>/`. Rename it into a
campaign when a second related case appears.

## Starting new work

1. **New top-level folder:** classify the work with the four definitions above. If it does not fit one category, stop and ask.
2. **New top-level folder:** search `docs/guides/` and `knowledge/` for prior art on the concrete question.
3. **New script in any category:** search `SCRIPTS.md` and `CODE_REGISTRY.md` (see "Registries" below) for a script or a `src/lib/*` module that does the same operation.
4. If a search finds a match, reuse or extend it. Do not create a duplicate.
5. If no match exists, create the folder with the skeleton above, or write the new script as a thin consumer of shared code.

### Scaffold a new investigation

Run this command. Do not create the folder by hand.

```
python scripts/dev/scaffold_investigation.py <case-id> [--title "Human-readable title"]
```

The command creates `investigations/<case-id>/{docs,scripts,tests}` and a stub `docs/<case-id>-notes.md`. The stub has an **Inputs used** block and a **Promote to knowledge** block. The command stages
(`git add`) each new path. It does not commit. It does not create a `data/` folder. It stops when `investigations/<case-id>/` exists.

## Input data and knowledge

Root `data/` is gitignored. It groups saved raw inputs by case, then by source: `data/<case-id>/<source>/`. A source folder appears only when something was saved.

Every case doc in `investigations/*/docs/` has an **Inputs used** block. The block states which sources the case used, and whether each one was saved or used by hand only.

**Each team member creates their own investigations.** The repo ships the empty `investigations/` and `queries/` folders and no case content.

**Promotion rule.** The case doc stays bound to one case. A finding that still matters with different IDs, dates or customers moves to `knowledge/<topic>.md`, with one line in `knowledge/README.md`.
Do this before you close the case. After the promotion, delete the raw `data/<case-id>/` of a bounded case.

Use ISO date prefixes for dated files: `YYYY-MM-DD_<artifact>.csv`, or `YYYY-MM-DD_YYYY-MM-DD_<artifact>.csv` for a range.

## Registries

`python scripts/dev/generate_scripts_registry.py --out <file>` writes a generated list of the scripts. Do not point it at `SCRIPTS.md`, because the team writes that file by hand. `python
scripts/dev/generate_code_registry.py` regenerates `CODE_REGISTRY.md`, the list of the scripts and shared modules. `python scripts/dev/check_project_taxonomy.py` lists the top-level folders that match
no category. It is advisory unless you pass `--strict`.
