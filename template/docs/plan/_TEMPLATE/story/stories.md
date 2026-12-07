<!-- Copy with the `story/` folder. Delete these HTML comments once filled in.
This file is the complete per-task implementation spec — a session should not need any other planning doc to execute a task, only CONTEXT.md + the repo + AGENTS.md. -->

# <Story title> — story specs

> One task per session; ritual in `docs/plan/README.md`. Why this story exists: `prompt.md`.

<!-- If this story changes persistent-storage schema: state here once, at the top —
"schema: use the exact definition in `schema.md`. Do not inline it below." -->

---

## <ID-1> — <title>

**Origin:** <optional: the scratch file, POC, review or investigation doc this task comes from>

**Files to change / create:**
- `<path>` — <what changes> (mark `(new)` if it does not exist yet)
- `<test path>` — <what it covers>

<!-- Optional — only if this project has a codebase knowledge graph or equivalent
structural-lookup tooling (Tier 3+). Delete this block entirely on a project that has no such tooling; do not leave it as a dead step. **Before any code (graph queries — do not write model
constructors from memory):**
- look up the exact field list / required vs optional for any model you construct
- look up every enum member you reference
- trace callers/callees if the change ripples -->

**What to implement:**

1. <behaviour rule with concrete values, not a restatement of the task title>
2. <behaviour rule>

**Tests (no network, no real external services):**
- `test_<specific_behaviour>` — <concrete input → assertion>
- `test_<specific_error_case>` — <concrete input → assertion>

**Verify:** <a command or check and its expected result>

**Commit:** `<type>(<scope>): <subject ≤60 chars>`

**As built:** <filled at close: where the code differs from this spec, or "as specified">

---

## <ID-2> — <title>

<!-- same structure -->
