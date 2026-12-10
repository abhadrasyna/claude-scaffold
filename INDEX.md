# Index of the hooks and scripts

This file lists each hook and each script that the scaffold installs. All paths are relative to the `template/` folder, which the installer copies into the target repo. A test in
`tests/test_scaffold_content.py` fails when a hook or a script is missing from this file. Add a line here when you add a hook or a script.

## Claude Code hooks (`.claude/settings.json`)

| Event | Script | Purpose |
|---|---|---|
| SessionStart | an inline `echo` | Reminds the agent of Steps 1 to 3 of `AGENTS.md`. |
| UserPromptSubmit | `scripts/dev/hooks/warn_long_session.py` | Warns once when a session has 100 calls or more. |
| PreToolUse (Bash) | `scripts/dev/hooks/guard_bash.py` | Asks before a shell command rewrites a file or writes to `/tmp`. |
| PreToolUse (Bash, Read) | `scripts/dev/hooks/warn_large_read.py` | Asks before a whole-file read of a large file. |
| PostToolUse (Edit, Write) | `scripts/dev/hooks/post_edit.py` | Formats the changed markdown or Python file. |
| PostToolUse (Edit, Write) | `python -m ste_lint.claude_hook` (`tooling/ste-lint/`) | Reports the STE writing-rule findings of a markdown file. |

## Copilot CLI hooks (`.github/hooks/`)

| File | Event | Script | Purpose |
|---|---|---|---|
| `.github/hooks/session-context.json` | sessionStart | an inline command | Reminds the agent of Steps 1 to 3 of `AGENTS.md`. |
| `.github/hooks/autopilot-checkpoint.json` | sessionStart, agentStop | `scripts/dev/hooks/autopilot_checkpoint.py` | Forces a plan checkpoint after each N turns. |
| `.github/hooks/session-close-trigger.json` | sessionStart, agentStop | `scripts/dev/hooks/session_close_on_commit.py` | Forces a `session-close` pass when a commit lands. |

## Pre-commit checks (`.pre-commit-config.yaml`)

| Check | Script or tool | Purpose |
|---|---|---|
| `md-line-length` | `scripts/dev/hooks/check_md_line_length.py` | Markdown lines have 200 characters or fewer. |
| `md-reflow` | `scripts/dev/reflow_md.py` | Markdown prose is filled to 200 characters. |
| `docs-plan-story-structure` | `tooling/docs-plan/check_story_structure.py` | Story folders have the right file set. |
| `docs-plan-story-content` | `tooling/docs-plan/check_story_content.py` | Story content is complete and not redundant. |
| `docs-plan-checkbox-consistency` | `tooling/docs-plan/check_checkbox_consistency.py` | Task checkboxes agree with their summaries. |
| `ruff-check`, `ruff-format` | ruff | Lint and format of Python code. |
| `mypy` | mypy | Type check of `src/`. |
| `pytest` | pytest | The whole test suite. |
| `bandit` | bandit | Security scan. |
| `detect-secrets` | detect-secrets | No new secret in a committed file. |
| `logging-contract` | `scripts/dev/hooks/check_logging_contract.py` | Entry points call `init_logging()`. |
| `new-file-registered` | `scripts/dev/hooks/check_new_file_registered.py` | New CLIs are in `SCRIPTS.md`. New notes are in `knowledge/README.md`. |
| `story-archive-check` | `scripts/dev/hooks/check_unarchived_stories.py` | Warns about a complete story that is not archived. |
| `context-size` | `scripts/dev/hooks/check_context_size.py` | The staged `CONTEXT.md` is 5,000 bytes or fewer. |
| `python-conventions`, `python-conventions-deleted-init` | `scripts/dev/hooks/check_python_conventions.py` | Package folders have `__init__.py`. No `StrEnum`. |
| `duplicate-skills` | `scripts/dev/hooks/check_duplicate_skills.py` | One skill name exists in one skill folder only. |
| `ste-lint` | `tooling/ste-lint/` | Warns about the STE writing rules. |

## Hook support modules

| Script | Purpose |
|---|---|
| `scripts/dev/hooks/payload.py` | Reads the hook input of Claude Code and of Copilot CLI. |
| `scripts/dev/hooks/venv_paths.py` | Finds the tools of the `.venv` on each operating system. |
| `scripts/dev/hooks/staged_git.py` | Reads the staged content from git. |

## Developer scripts (`scripts/dev/`)

| Script | Purpose |
|---|---|
| `scripts/dev/tasks.py` | Runs the project tasks: `venv`, `test`, `lint`, `lint-fix`, `typecheck`, `all`. |
| `scripts/dev/reflow_md.py` | Fills markdown prose to 200 characters per line. |
| `scripts/dev/archive_completed_story.py` | Moves a complete story of `docs/plan/` to `docs/archive/`. |
| `scripts/dev/check_project_taxonomy.py` | Lists the top-level folders that match no category. |
| `scripts/dev/generate_code_registry.py` | Generates `CODE_REGISTRY.md`. |
| `scripts/dev/generate_scripts_registry.py` | Generates a list of the scripts. |
| `scripts/dev/promote_scratch_scripts.py` | Promotes a stable scratch script to `scripts/dev/`. |
| `scripts/dev/scaffold_investigation.py` | Creates a new investigation folder with a stub case doc. |

## Transcript scripts (`scripts/transcripts/`)

| Script | Purpose |
|---|---|
| `scripts/transcripts/session_token_usage.py` | Reports counts, sizes and tool names of a session. |
| `scripts/transcripts/transcript_io.py` | Reads a session transcript. Used by the report script. |

## Shared library (`src/lib/logging/`)

| Module | Purpose |
|---|---|
| `src/lib/logging/bootstrap.py` | `init_logging(slug)`: the one call that an entry point makes. |
| `src/lib/logging/setup.py` | Configures the root logger. |
| `src/lib/logging/context.py` | Binds the flow-correlation id. |
| `src/lib/logging/dated_logs.py` | Names and prunes one log file for each day. |
| `src/lib/logging/redact.py` | Masks values that are not on an allow-list. |

## Skills, agents and rules

| Item | Path | Purpose |
|---|---|---|
| Claude skill `commit` | `.claude/skills/commit/` | The commit workflow. |
| Claude skill `story-writer` | `.claude/skills/story-writer/` | Writes a story or an epic. |
| Copilot skill `commit` | `.github/skills/commit/` | The commit workflow. |
| Copilot skill `session-close` | `.github/skills/session-close/` | End-of-session audit. |
| Copilot skill `investigation-doc-sync` | `.github/skills/investigation-doc-sync/` | Syncs the findings of a case into its doc. |
| Agent `python-implementer` | `.claude/agents/python-implementer.md` | Builds one specified story task. |
| Agent `code-reviewer` | `user-level/agents/code-reviewer.md` | Reviews a diff. Installed into the user folder. |
| Rule `terse-style` | `.claude/rules/terse-style.md` | Short chat replies. |
