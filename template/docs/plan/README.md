# `docs/plan/` — story and epic tracking

One folder per unit of work. See `_TEMPLATE/README.md` for how to start a new one.

## Working a story

The one home for the session ritual; story `prompt.md` files link here instead of repeating it.

1. Read `CONTEXT.md` and state `CONTEXT.md ✓` in your first response.
2. Read the story's `prompt.md`, then take the first unchecked `- [ ]` in its `tasks.md` and do only that task. For an epic, start at the epic `prompt.md` router instead.
3. Read that task's spec in `stories.md` by its `## <ID>` heading, not the whole file. If the task's `Owner` or `Model` is not you, stop and say so.
4. One task per session: implement, run the `Verify:` step, run the `Review` gate if one is named, name each new CLI in `SCRIPTS.md` and each new note in `knowledge/README.md` (the hook
   `new-file-registered` still asks for a `CONTEXT.md` mention until its follow-up task), commit (execute it, do not draft it). Then stop.
5. After the commit: set `SHA:` on the task line, tick the box, add an `**As built:**` line to the spec where the code differs from it, and, for an epic sub-story, the status column in the epic
   `README.md`. The status of a task lives in `tasks.md` only. Update the plan entry in `CONTEXT.md` only when the story opens or closes. When the whole story is done, archive it with `git mv
   docs/plan/<slug> docs/archive/<slug>` and update any path references.

## Conventions

### Story-folder file set

A story folder is a leaf: it has its own `prompt.md` (why the story exists, what task to do next) and a working task list. Required:

| File | Required? | Holds |
|---|---|---|
| `prompt.md` | required | Why the story exists, scope guard, load hints, what is not covered. |
| `tasks.md` | required | The working checkbox list — one `- [ ]`/`- [x]` per task id, top to bottom. |
| `stories.md` | required | Per-task spec: files, behaviour rules, tests, `Verify:`, commit message, `As built:`. |
| `schema.md` | conditional | DDL, when the story changes persistent-storage schema. |
| `plan.md` / `spec.md` | optional | File-by-file plan for a large story — no task checkboxes. |

### Epic-folder file set

An epic is a container: `prompt.md` (router — lists its stories in fixed order) + `README.md` (shared brief) at the root, plus one story sub-folder per story. The epic root carries **no `tasks.md`**
of its own — every checkbox lives in a sub-story's `tasks.md`.

**Phase0 workflow:** stories are created standalone at the top level of `docs/plan/` (`docs/plan/<slug>/` with `prompt.md` + `tasks.md` + `stories.md`) — no epic wrapper required. Once a handful of
related stories exist, they may be moved together under a new epic folder (`prompt.md` + `README.md` router, stories nested underneath). Until that grouping decision is made, go with plain story
folders only.

### Content checks

`tooling/docs-plan/check_story_content.py` (pre-commit hook `docs-plan-story-content`) checks what is written in a story folder. Errors block the commit; warnings are reported only.

- error: leftover template placeholders (`<ID-1>`, `<path>`, `<step>`, `<Story title>`, `SHA: <—>`) outside code.
- error: a task in `tasks.md` with no `## <ID>` spec in `stories.md`, or a spec with no task.
- error (warn if the task is ticked): a spec with no files header, no `**Verify:**` line (a `**Tests:**` block alone is not enough), or no `**Commit:**` line.
- warn: a "What to implement" step or "Story done when" line that repeats its task title.
- warn: generic test names (`test_happy_path`, `test_error_path`, `test_edge_case`).
- warn: a ticked task whose SHA does not resolve to a commit.
- warn: more than 10 open tasks, a spec over 60 lines, or `stories.md` over 2,000 words — split the story or make an epic.
- warn: a paragraph of 15 or more words repeated verbatim in two files of one folder.

### Extra files

No tracked non-`.md` file belongs in a plan folder. An extra `.md` beyond the sets above must not carry `- [ ]` task checkboxes — those belong in `tasks.md` only, so nothing mirrors task state and
nothing can drift.

### Task-line format

Each task id (`**ID**`) carries exactly one checkbox, in `tasks.md`'s working list. A `## Story done when` / `## Epic done when` summary block is prose criteria only — no checkboxes there.

### Archiving a completed story

When the `tasks.md` of a story says `Open: none`, run `python scripts/dev/archive_completed_story.py <slug>`. The script moves the folder to `docs/archive/<slug>` with `git mv`, rewrites each
`docs/plan/<slug>` cross-reference in tracked markdown, and reflows the lines that become too long. The `story-archive-check` pre-commit hook warns about a story that is complete but not archived.
