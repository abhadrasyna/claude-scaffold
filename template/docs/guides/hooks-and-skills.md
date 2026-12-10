# Hooks, skills and agents of this project

This guide explains each hook, skill, agent and check that the scaffold installs. Read it when you want to know what runs, when it runs and how to switch it off.

A hook is a small script. Claude Code runs it at a fixed event of a session, for example before a tool call. A pre-commit check is a different thing. Git runs it when you commit.

## Claude Code hooks (`.claude/settings.json`)

All hooks fail open. When the input is bad or a file is missing, the hook prints nothing and exits with code 0. A hook bug never blocks a session. A hook that asks for approval never denies.

| Event | Hook script | What it does |
|---|---|---|
| SessionStart | a plain `echo` command | Prints a reminder of Steps 1 to 3 of `AGENTS.md`. Claude must read `CONTEXT.md`, write `CONTEXT.md ✓`, state a plan and wait for a go-ahead. |
| UserPromptSubmit | `scripts/dev/hooks/warn_long_session.py` | Warns once when a session has 100 calls or more. Each call reads the whole context again, so a long session costs more for each call. |
| PreToolUse (Bash) | `scripts/dev/hooks/guard_bash.py` | Asks before a command that changes a file behind the Edit and Write tools. |
| PreToolUse (Bash and Read) | `scripts/dev/hooks/warn_large_read.py` | Asks before a whole-file read of a large file. |
| PostToolUse (Edit and Write) | `scripts/dev/hooks/post_edit.py` | Formats the file that Claude just changed. |
| PostToolUse (Edit and Write) | `python -m ste_lint.claude_hook` | Checks an edited markdown file against the STE writing rules and reports the findings. |

### warn_long_session.py

- It counts the calls in the transcript of the session.
- It skips a transcript that is smaller than 300,000 bytes, because such a session cannot have 100 calls.
- After the warning, it writes the marker `logs/warn-long-session-<session id>.txt`. The hook then exits at once for the rest of the session.
- To change the limit, edit `THRESHOLD` and `MIN_BYTES` in the script.
- It works only under Claude Code. Copilot CLI sends no transcript path for this event.

### guard_bash.py

The hook asks in these four cases:

1. The command uses `sed -i` or `sed --in-place`.
2. The command runs `python -c` or a Python heredoc that writes a file.
3. The command uses `cat >`, `cat >>` or `tee` to write into a file of the repo. A redirect into `logs/` stays allowed.
4. The command writes to `/tmp` or `/private/tmp`.

The reason is that Edit and Write show a diff and leave a clear record. A shell rewrite does not. The `/tmp` rule is a project rule: scratch work goes into `scratch/`. The `/tmp` check does not know
the temporary folders of Windows.

### warn_large_read.py

- A whole-file `Read` (no `offset` and no `limit`) or a `cat FILE` of a file over 30,000 bytes triggers an ask.
- A second whole-file read of the same unchanged file in the same session asks again.
- The hook keeps the paths and change times in `logs/warn-large-read-<session id>.txt`.
- To change the size limit, edit `LIMIT_BYTES`.

### post_edit.py

- For a `.md` file, it runs `scripts/dev/reflow_md.py` (rewrites the file in place) and then `check_md_line_length.py`.
- For a `.py` file, it runs `ruff format` and then `ruff check`.
- It reports only when something needs attention: the file was rewritten, findings remain, a tool is missing or a tool timed out.
- It uses the tools of the project `.venv`. Without a `.venv`, it reports that the tool was not found.

### The support modules

- `payload.py` reads the hook input of Claude Code and of Copilot CLI and gives one common object. It also writes the key names of each call to `logs/hook-calls.log`.
- `venv_paths.py` finds the tools of the `.venv` on Linux, macOS and Windows.
- `staged_git.py` reads the staged content from git. The commit checks use it.

## Pre-commit checks (`.pre-commit-config.yaml`)

Git runs these checks at each commit, after you run `pre-commit install` once in the clone. A failed check stops the commit. Never use `--no-verify`.

| Check | What it enforces |
|---|---|
| `md-line-length` | A markdown line has 200 characters or fewer. Put `<!-- lint-ignore-length -->` on the line before a line that must be long. |
| `md-reflow` | Markdown prose is filled to 200 characters. `scripts/dev/reflow_md.py` fixes it. |
| `docs-plan-*` (three checks) | The story folders under `docs/plan/` have the right files, complete task specs and checkboxes that agree with their summaries. |
| `ruff-check`, `ruff-format` | Lint and format of Python code. |
| `mypy` | Type check of `src/`. |
| `pytest` | The whole test suite. |
| `bandit` | Security scan of `src/` and `scripts/`. |
| `detect-secrets` | No new secret in a committed file. The baseline is `.secrets.baseline`. |
| `logging-contract` | An entry point in `scripts/` calls `init_logging()` (or `setup_logging()`). `logging.basicConfig` is allowed only in `src/lib/logging/setup.py`. No bare `getLogger(__name__)`. |
| `story-archive-check` | Warns when a story under `docs/plan/` is complete but not archived. It never blocks. `scripts/dev/archive_completed_story.py` archives it. |
| `new-file-registered` | A new CLI in `scripts/` is in `SCRIPTS.md`. A new note in `knowledge/` is in `knowledge/README.md`. |
| `context-size` | The staged `CONTEXT.md` is 5,000 bytes or fewer, because it loads at the start of each session. |
| `python-conventions`, `python-conventions-deleted-init` | Each package folder has an `__init__.py`. No `StrEnum`. |
| `duplicate-skills` | One skill name does not exist in two skill folders. |
| `ste-lint` | Warns about the STE writing rules in markdown. It never fails a commit. |

## Skills (`.claude/skills/`)

A skill is a text file of instructions that Claude loads when a task matches its description.

### commit

Use it when you ask for a commit, or after an approved change that ends in a commit. The skill runs five steps:

1. Review the diff (`git diff HEAD`).
2. Run the tests. A failing test stops the commit.
3. Write the message in the project format: `type(scope): subject`, then `Why:` and `What:` lines.
4. Stage the named files only, and commit. Never use `git add .` and never use `--no-verify`.
5. Show the SHA with `git log --oneline -1`. The phase is not closed until the SHA appears.

### story-writer

Use it to write or change a story or an epic under `docs/plan/`. It asks for all missing inputs in one message. It forces a read of the code before writing, turns each unknown into its own task "(not
designed)", and limits each task to one commit of about 400 changed lines. The checks of `docs/plan/README.md` then verify the result.

## Copilot CLI hooks (`.github/hooks/*.json`)

Copilot CLI runs these hooks from the repo root. They use only the standard library. Their state lives in `<gitdir>/copilot-hooks/`.

| File | Event | Script | What it does |
|---|---|---|---|
| `session-context.json` | `sessionStart` | an inline command | Prints the reminder of Steps 1 to 3 of `AGENTS.md`. |
| `autopilot-checkpoint.json` | `sessionStart`, `agentStop` | `scripts/dev/hooks/autopilot_checkpoint.py` | Counts turns. After each N turns it blocks once, so the agent states a plan and waits for a go-ahead. |
| `session-close-trigger.json` | `sessionStart`, `agentStop` | `scripts/dev/hooks/session_close_on_commit.py` | Records `HEAD` at the start. When a commit lands, it forces one `session-close` pass. |

## Copilot CLI skills (`.github/skills/`)

- **commit** — the same five-step commit workflow as the Claude skill.
- **session-close** — an end-of-session audit of the protocol steps and the token use. It writes `suggestions.md` and `session_audit.jsonl`, which are gitignored.
- **investigation-doc-sync** — copies the findings of a case from earlier sessions into the case doc, with a cursor and a provenance table. It tells you to promote reusable findings to `knowledge/`.

## Agents (`.claude/agents/` and the user-level folder)

An agent is a separate worker with its own context and a fixed tool list.

- **python-implementer** (project level, model `sonnet`) builds one fully specified story task: the code, the tests and the registry entries. It cannot use git and cannot ask you questions. It returns
  a fixed report.
- **code-reviewer** (user level, model `opus`, read-only) reviews a diff or a branch for real bugs, security problems and logic errors. It ignores style. The installer puts it in your Claude user
  folder.

## Rules (`.claude/rules/`)

`terse-style.md` sets the style of chat replies: short, exact, no opening announcement, and full sentences for plans, questions, warnings and anything saved to a file.

## User-level rules (installed into your Claude folder)

The installer adds a marked block to the `CLAUDE.md` of your Claude folder. It holds two sets of rules that apply to all your projects: the working rules (approval before a non-trivial action, commit
after each approved change, no throwaway scripts, no flattery and no hedging, ask and do not assume, use the `code-reviewer`) and the short STE writing rules. Edit only the text outside the markers.
The installer replaces the text between the markers at each run.

## Tools

| Tool | Command | Purpose |
|---|---|---|
| Task runner | `python scripts/dev/tasks.py <task>` | `venv`, `test`, `lint`, `lint-fix`, `typecheck` and `all`. It works without `make`, so it works on Windows. |
| Markdown reflow | `python scripts/dev/reflow_md.py FILE` | Fills prose to 200 characters. `--check` only reports. |
| STE linter | `python -m ste_lint --warn-only FILE` | Checks the STE rules STE001 to STE006: long sentence, passive voice, semicolon, contraction, Latin abbreviation, preferred word. |
| Token report | `python scripts/transcripts/session_token_usage.py --session-id ID` | Counts, sizes and tool names of a session. It never prints message text. |

## Not in this scaffold

These items of the original project were left out because they depend on that project:

- the `exchange` skill and the `deny_stop_cases.py` hook (a two-model workflow that needs Copilot CLI).
- the `claude_discussion_record.py` hook (it commits by itself into `docs/design/`).
- the agents, guides and scripts of the data-source domain of that project.
- the status line wrapper.
