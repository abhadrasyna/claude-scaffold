---
name: story-writer
description: Write a placeholder-free docs/plan story or epic with concrete, commit-sized task specs. Use when writing, planning or rewriting one; not for ad-hoc plans with no docs/plan folder.
---

# Story Writer

Content rules for a story spec. Ritual, file set and checks live in `docs/plan/README.md` ("Working a story", "Content checks"), the scaffold in `docs/plan/_TEMPLATE/` (copy `story/` or `epic/`), and
project rules in `AGENTS.md`; link to them, never restate them. Look at a finished story under `docs/archive/` as a model, when one exists.

1. **Inputs.** If any are missing, ask for all of them in ONE message: slug; the why in 1–3 sentences; the origin (scratch file, POC, review, investigation doc); the modules in scope; the operating
   mode (one-off or scheduled, data retention, one target or many). Never ask for what the prompt already gives.
2. **Read before writing.** Open the origin and the code it touches (grep or a scoped read, not a survey). Never spec a file you have not opened.
3. **Unknowns.** List them. Each becomes its own task titled "... (not designed)" whose spec says "not designed — design with the user first" (the LS-5 pattern; the content check exempts it). Never
   guess a design to fill the gap.
4. **Size.** One task = one commit of about 400 changed lines or less. Split a larger task before writing it.
5. **Per task, every spec has:**
   - files, each marked `(new)` if it does not exist yet;
   - numbered behaviour rules, each with a concrete value (a limit, a name, a format), and at least one "never" rule;
   - tests with concrete inputs and assertions; never `test_happy_path`, `test_error_path` or `test_edge_case`;
   - a `**Verify:**` line (a command and its expected result) and a `**Commit:**` line;
   - where the user must choose, an open decision with options and a **Recommendation**;
   - no step that repeats its task title, and no leftover `<placeholder>`.
6. **Each fact once.** State it in `prompt.md` and link to it from `stories.md`/`tasks.md`; never copy `AGENTS.md` or README text in.
7. **Finish.** Run all four, fix every error, and report the actual output; never claim a check passed that you did not run. If a script is missing, say so and apply its rules by hand.
   ```bash
   python scripts/dev/reflow_md.py <files>
   python tooling/docs-plan/check_story_structure.py --all
   python tooling/docs-plan/check_checkbox_consistency.py
   python tooling/docs-plan/check_story_content.py docs/plan/<slug>
   ```
8. **Review.** Show the user the folder for review before writing any code (the LS-0 step).
9. **At task close,** add a one-line `**As built:**` note to the spec wherever the code differs from it.
