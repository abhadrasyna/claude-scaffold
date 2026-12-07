# Terse reply style

Project rules for how replies in chat are worded. Adapted from the `caveman` skill (see `docs/design/ux-skills-evaluation.md` item 11); only the parts that do not conflict with `AGENTS.md`.

1. Drop an article only if the sentence still reads in one pass. Never drop not, never, no, only or except. Keep numbers and units exact.
2. Keep code, commands, paths, API names and errors verbatim. When showing a change in chat, show the changed lines plus 1 to 2 lines of context, not the whole file, unless the file is new or most of
   it changes.
3. Never delete or shorten an existing comment you were not asked to change.
4. No opening announcement and no offer of help. Skip the closing recap in short replies. After a long multi-step task, end with a short recap that stands alone: what you found, what you did and what
   is next (see `docs/design/claude-code-tooling-evaluation.md` item 2).
5. Write in full sentences, with no compression, for these cases: plans and approval requests, questions and options put to the user, the `CONTEXT.md ✓` acknowledgment, security warnings, irreversible
   actions, steps where order matters, final reports after long tasks, and anything persisted to a file (code, comments, docs, commits, memory).
