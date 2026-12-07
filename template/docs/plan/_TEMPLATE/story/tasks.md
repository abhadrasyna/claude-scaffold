<!-- Copy the whole `story/` folder to docs/plan/<slug>/ (single story) or
docs/plan/<epic-slug>/<story-slug>/ (epic sub-story). Delete these HTML comments once filled in. -->

# <Story title> — tasks

Work top-down: do only the first unchecked task; its spec is the same id in `stories.md`.

**Open: <task ids>.**

<!-- Task-line format: one `- [ ]` per task, five `|`-separated fields. Owner/Model/Review
are filled now, at authoring time; SHA stays `—` until the task's commit lands, then set the real SHA and tick the box. Owner: who/what implements it — you, a named AI agent, or a named collaborator.
Model: the model id if Owner is an AI agent, else n/a. Review: the review gate this task needs — a named review step/agent, or "none" for
          docs-only work. Leave this project-specific; it is free text, not a fixed roster. -->

- [ ] **<ID-1>** — <what this task does> | Owner: <who> | Model: <model-id|n/a> | Review: <gate|none> | SHA: <—>
- [ ] **<ID-2>** — <what this task does> | Owner: <who> | Model: <model-id|n/a> | Review: <gate|none> | SHA: <—>

## Story done when

<!-- Prose, NO `- [ ]` checkboxes. Each line names something observable — a command and its
result, a file that exists, a count — and does not restate the task line. -->

- **<ID-1>** — <observable criterion>
- **<ID-2>** — <observable criterion>

## After each task

See `docs/plan/README.md` "Working a story", step 5.
