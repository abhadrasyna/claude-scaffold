# SCRIPTS.md — script registry

Check here before writing a new script. Add an entry (path, purpose, inputs, output) for every new script. Find the entry of one script with `grep -n '^## `scripts/<group>/<name>.py`' SCRIPTS.md` and
read only that entry once this file grows large.

## Layout

A script lives in the group folder of its domain.

- `scripts/dev/` — dev tooling (`tasks`, `reflow_md`, the story archive, the registries, the investigation scaffold), with the agent hooks and the commit checks in `scripts/dev/hooks/`
- `scripts/transcripts/` — readers of Claude Code session transcripts

Add a group folder for each new domain, for example `scripts/<domain>/`, and list it here.

## `scripts/dev/tasks.py`

- **Purpose:** run the project tasks on Linux, macOS and Windows. The `Makefile` calls it.
- **Inputs:** a task (`venv`, `test`, `lint`, `lint-fix`, `typecheck`, `all`), optional `--python` (the Python that creates `.venv`) and `--path` (one test file or folder).
- **Output:** the output of the tools. Exit code 0 only when all commands pass.

## `scripts/dev/reflow_md.py`

- **Purpose:** fill markdown prose paragraphs to 200 characters or fewer per line. The `post_edit` hook and the `md-reflow` pre-commit hook call it.
- **Inputs:** one or more markdown files, optional `--check` (report only, change nothing).
- **Output:** the rewritten files, or a list of the files that need a reflow with `--check`.

## `scripts/dev/hooks/guard_bash.py`

- **Purpose:** PreToolUse hook for Bash. Ask before a command rewrites a file behind the Edit and Write tools, or writes to `/tmp`.
- **Inputs:** the hook JSON on stdin.
- **Output:** a `permissionDecision: ask` JSON when a guarded pattern is found, otherwise nothing.

## `scripts/dev/hooks/warn_large_read.py`

- **Purpose:** PreToolUse hook for Read and Bash. Ask before a whole-file read of a large file, and before a second read of an unchanged file.
- **Inputs:** the hook JSON on stdin.
- **Output:** a `permissionDecision: ask` JSON, or nothing. It keeps a record in `logs/`.

## `scripts/dev/hooks/warn_long_session.py`

- **Purpose:** UserPromptSubmit hook. Warn once when a session passes 100 calls.
- **Inputs:** the hook JSON on stdin (it reads the transcript).
- **Output:** one `additionalContext` warning, then a marker file in `logs/`.

## `scripts/dev/hooks/post_edit.py`

- **Purpose:** PostToolUse hook for Edit and Write. Reflow an edited markdown file, and format and lint an edited Python file.
- **Inputs:** the hook JSON on stdin.
- **Output:** one `additionalContext` note when something needs attention, otherwise nothing.

## `scripts/dev/hooks/check_context_size.py`

- **Purpose:** pre-commit check. Fail when the staged `CONTEXT.md` is larger than 5,000 bytes.
- **Inputs:** none. It reads the git index.
- **Output:** a message and exit code 1 on failure.

## `scripts/dev/hooks/check_duplicate_skills.py`

- **Purpose:** pre-commit check. Fail when one skill name exists under two skill roots.
- **Inputs:** none. It lists the skill folders.
- **Output:** a message and exit code 1 on failure.

## `scripts/dev/hooks/check_logging_contract.py`

- **Purpose:** pre-commit check. Block entry points in `scripts/` that break the logging rules of `AGENTS.md`.
- **Inputs:** the staged file names.
- **Output:** one line for each violation and exit code 1 on failure.

## `scripts/dev/hooks/check_md_line_length.py`

- **Purpose:** pre-commit check. Fail when a markdown line is longer than 200 characters.
- **Inputs:** markdown files.
- **Output:** one line for each long line and exit code 1 on failure.

## `scripts/dev/hooks/check_new_file_registered.py`

- **Purpose:** pre-commit check. Block a new knowledge note or CLI that `knowledge/README.md` or `SCRIPTS.md` does not name.
- **Inputs:** none. It reads the git index. Optional `--rev` reads a commit instead.
- **Output:** one line for each unregistered file and exit code 1 on failure.

## `scripts/dev/hooks/check_python_conventions.py`

- **Purpose:** pre-commit check. Every package folder has an `__init__.py`, and no code uses `StrEnum`.
- **Inputs:** the staged file names. Optional `--deletions` checks staged deletions of `__init__.py`.
- **Output:** one line for each violation and exit code 1 on failure.

## `scripts/transcripts/session_token_usage.py`

- **Purpose:** report the token use of Claude Code session transcripts: counts, sizes and tool names only.
- **Inputs:** `--session-id`, or one or more `--transcript FILE`, and optional `--show-command` and `--show-path`. The transcripts are in `$CLAUDE_CONFIG_DIR/projects/` (default
  `~/.claude/projects/`).
- **Output:** a text report on stdout. A malformed transcript line stops the run with an error that names the line.

## `scripts/dev/archive_completed_story.py`

- **Purpose:** archive a complete story or epic of `docs/plan/` to `docs/archive/`. It runs `git mv`, rewrites each cross-reference in tracked markdown and reflows the lines that become too long.
- **Inputs:** the story slug.
- **Output:** the moved folder and the rewritten markdown files. It does not commit.

## `scripts/dev/check_project_taxonomy.py`

- **Purpose:** list the top-level folders that match no category of `docs/guides/project-taxonomy.md`.
- **Inputs:** optional `--root`, optional `--strict` (exit code 1 when a folder is unclassified).
- **Output:** one line for each unclassified folder.

## `scripts/dev/generate_code_registry.py`

- **Purpose:** generate `CODE_REGISTRY.md`, an inventory of the reusable code of investigations, experiments, pipelines, tools and `src/lib/`. Search it before you write a new script.
- **Inputs:** optional `--root` and `--out`.
- **Output:** `CODE_REGISTRY.md`.

## `scripts/dev/generate_scripts_registry.py`

- **Purpose:** generate a list of the scripts of `scripts/` and the old scratch probes of `scratch/`.
- **Inputs:** optional `--root` and `--out`. Use `--out`, because the default output is this file.
- **Output:** the generated list.

## `scripts/dev/promote_scratch_scripts.py`

- **Purpose:** promote a stable scratch script (30 days old or more) into `scripts/dev/`.
- **Inputs:** `--list` (show the candidates) or `--script <file>` (promote one), optional `--days`.
- **Output:** the candidate list, or the moved script.

## `scripts/dev/scaffold_investigation.py`

- **Purpose:** create `investigations/<case-id>/{docs,scripts,tests}` and a stub case doc with the **Inputs used** and **Promote to knowledge** blocks.
- **Inputs:** the case id, optional `--title`.
- **Output:** the new folder, staged with `git add`. It does not commit.

## `scripts/dev/hooks/autopilot_checkpoint.py`

- **Purpose:** Copilot CLI hook. It forces a plan and go-ahead checkpoint after each N turns of an autopilot run.
- **Inputs:** `--init` (at `sessionStart`) or `--check` (at `agentStop`), and the hook JSON on stdin.
- **Output:** a `decision: block` JSON when the turn limit is reached, otherwise nothing.

## `scripts/dev/hooks/session_close_on_commit.py`

- **Purpose:** Copilot CLI hook. It forces one `session-close` pass when a commit lands in the session.
- **Inputs:** `--init` (at `sessionStart`) or `--check` (at `agentStop`), and the hook JSON on stdin.
- **Output:** a `decision: block` JSON when `HEAD` moved, otherwise nothing.

## `scripts/dev/hooks/check_unarchived_stories.py`

- **Purpose:** pre-commit check. It warns when a story of `docs/plan/` is complete but not archived. It never blocks.
- **Inputs:** none.
- **Output:** one warning line for each unarchived story. Exit code 0.
