<!-- Copy the whole `epic/` folder to docs/plan/<epic-slug>/, then copy
docs/plan/_TEMPLATE/story/ into it once per story. Delete these HTML comments. -->

# <Epic title> — prompt (router)

Central entry point for this epic. Your work-session entry skill loads this file, **not** a sub-story `prompt.md`. Session ritual: `docs/plan/README.md` "Working a story". Follow the steps below to
find the one task to run.

**Origin:** `README.md` in this folder — the epic index. Read it if you have not this session; it carries the scope decisions, the ordered story list, and the cross-cutting constraints this router's
logic depends on.

---

## Step 1 — find the next task

Story order is fixed — it is the row order of the **Stories** table in this folder's `README.md`. Keep this list identical to that table:

1. `<story-a>/` — <one line>
2. `<story-b>/` — <one line> (blocked by: `<story-a>` complete)
3. `<story-c>/` — <one line> (blocked by: `<story-b>` complete)

Do not jump ahead even if a later story looks more urgent.

Open `<story-a>/tasks.md`. If it has any unchecked `- [ ]` line, the first one (top to bottom) is your task — stop searching, go to Step 2. Only if every box in `<story-a>/tasks.md` is checked: open
`<story-b>/tasks.md`, first unchecked line is your task. And so on. If every sub-story `tasks.md` is fully checked, the epic is complete — say so and stop; do not invent new work.

## Step 2 — confirm you are the right owner

The task line carries `| Owner: … | Model: … | Review: … | SHA: …`. Read it before doing anything.

- If `Owner` does not match the agent running this session, **stop** and report: which task you found, what it is routed to, and that this session should not implement it.
- If `Model` names a model this session is not running, say so before proceeding.
- Note the `Review` gate now — if it names a review agent or step, that gate is mandatory before commit per this project's own `AGENTS.md`. (Delete this line if the project has no such gate yet.)

## Step 3 — load the sub-story context

Read that story's own `prompt.md` for its hard constraints (test-gate command, non-fatal contracts, coordination checks) and its `stories.md` for the task's full spec. If the story has a `schema.md`,
read it before any storage-layer work.

## Step 4 — implement, verify, record

Follow `docs/plan/README.md` "Working a story" steps 4–5, plus this epic's `README.md` status column. **Stop** after one task.
