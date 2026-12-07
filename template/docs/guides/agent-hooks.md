# Agent hooks

Read this guide before you change a hook or `.claude/settings.json`. The file `docs/guides/hooks-and-skills.md` explains each hook and skill.

Claude Code and Copilot CLI can both run the hooks of `.claude/settings.json`. The hooks read the payload through `scripts/dev/hooks/payload.py`, answer in the format of the tool that called them
(Copilot sets `COPILOT_PROJECT_DIR`) and always exit 0. `logs/hook-calls.log` records the key names of each call.

`.claude/settings.json` enforces some of these rules during the session:

- a session-start reminder of Steps 1-3 (including `CONTEXT.md ✓`);
- auto-reflow of an edited markdown file, and `ruff` format and check of an edited Python file;
- a Bash guard that asks before `sed -i`, inline Python or `cat >` file rewrites and `/tmp` output paths;
- a warning before a whole-file read of a large file;
- a warning once a session passes 100 calls.

Approval before acting and "ask, do not assume" stay prose.

## The settings file is generated

`.claude/settings.json` and `.pre-commit-config.yaml` come from templates (`*.tmpl`) that the scaffold installer filled with the path of the project `.venv`. On Windows the hook commands need Git
Bash. When you change a hook command, change it in the generated file. The installer never overwrites an existing file. A project that you create later gets the old command, unless you also change the
scaffold template.

## Automatic commits

No hook in this scaffold commits by itself. Keep it that way unless the team decides it and writes the decision here.
