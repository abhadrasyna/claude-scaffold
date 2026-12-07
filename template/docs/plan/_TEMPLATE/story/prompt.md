<!-- Copy the whole `story/` folder to docs/plan/<slug>/ (single story) or
docs/plan/<epic-slug>/<story-slug>/ (epic sub-story). <slug> is kebab-case: no date prefix, no <slug>_ prefix on the files inside. Delete these HTML comments. -->

# <Story title> — prompt

> One-line statement of what this story delivers.

Session ritual: `docs/plan/README.md` "Working a story". The task list is `tasks.md` (it holds the overview and the done criteria); specs are in `stories.md`.

## Why this story exists

<!-- 1–3 short paragraphs. The problem, the trigger, the decision that scoped it. A reader
should understand why this exists without opening any other file. State each fact here once; other files link to it. -->

## Scope guard

<!-- What this story does NOT touch. Name the modules / files in bounds and out of bounds.
State whether it changes runtime behaviour or is docs/tooling only. -->

## Session-start load hints

<!-- Which docs a session must read beyond CONTEXT.md, naming the section or file, not "the
repo". Delete the ones that don't apply. If this story changes persistent-storage schema, it carries a `schema.md` — name it here and say "read it before any storage-layer work." -->

## Perspectives not covered

<!-- At least one thing this story's design doesn't address, so a reviewer knows what was
consciously left out rather than missed. Write "none identified" only if genuinely nothing comes to mind. -->
