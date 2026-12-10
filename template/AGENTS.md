# {{PROJECT_NAME}} — AI Assistant Pre-Task Protocol

> Auto-loaded at session start. Keep this file thin. Push bulky detail into a lazily loaded skill or a guide under `docs/guides/` once this file stops fitting on one screen.

## Two tools, one set of rules

This repo runs under Claude Code and can run under Copilot CLI. Where a rule of this repo is stricter or more specific than a global instruction, the repo rule wins. The memory of Claude Code is
invisible to Copilot, so a fact that both tools need goes into `knowledge/` or `CONTEXT.md`.

## Step 1 — Read CONTEXT.md first

Read `CONTEXT.md` before writing any code. State `CONTEXT.md ✓` verbatim in your first user-facing response. Reading the file without the visible acknowledgment leaves no record that this step ran.

## Step 2 — Confirm scope

If the prompt does not name specific files, ask before starting. One clarifying question beats building the wrong thing.

**Before assuming code is wanted at all:** a project idea that sounds like software does not mean code should be written yet. Confirm whether this session wants an implementation (a real `src/`, a
chosen language, storage and framework), or is still in design or planning (markdown notes, a `docs/` folder, a story to write up). If code is confirmed wanted, confirm which files change. Tests are
required by default.

## Step 3 — State plan, wait for go-ahead

> Plan: [one sentence] → touches [file1, file2] → tests in [test file] → commit. Proceed?

If the plan touches more than 2 files, wait for explicit go-ahead.

## Story and epic planning (`docs/plan/`)

Before you write, plan or change a story or epic, read `docs/guides/story-planning.md`. Run `pre-commit install` once per clone, or no hook runs on `git commit`.

## Step 4 — Tests are mandatory

Every public function needs one happy-path test and one error or edge-case test. No network in tests.

## Step 5 — Close the phase (docs → tests → commit)

A phase is not complete until all three are done.

**5a — Update docs:** a new CLI goes into `SCRIPTS.md`, a new note goes into `knowledge/README.md`, and a new module under `src/` needs no entry.

**5b — Verify tests green** before committing.

**5c — Commit:** use the `commit` skill's message format. The commit must be executed. A written-out message is not a commit.

## Python conventions

- Python 3.10+, type hints on all public function signatures.
- Functions of 10–20 lines are typical. Split only when it improves clarity.
- `Decimal` for monetary values, never `float` — only if this project touches money.
- Offline-first tests: zero network, zero real tokens, zero real databases by default.
- `(str, Enum)` for string enums. Never use `StrEnum`, because it needs Python 3.11 or later.
- `pyproject.toml` plus `requirements.txt` and `requirements-dev.txt` (not a `pyproject.toml`-only dependency model).
- Call `init_logging("<slug>")` from `src/lib/logging/bootstrap.py` once at process start. It calls `setup_logging()` and binds a flow-correlation id that every log line shows. Never call `logging.basicConfig` elsewhere. Never use a bare `logging.getLogger(__name__)` in `scripts/`, because it loses
  the module context when the script runs as `__main__`.
- Every new package directory under `src/`, `scripts/` or `tests/` needs an `__init__.py`, even a one-line comment.
- Design principles beyond the basics (SOLID as checkable triggers, named patterns): `PYTHON_DESIGN.md`. Load it on trigger only. It is not resident here.

## Artifacts and knowledge

Before you save an export or a HAR capture, or record a reusable finding, read `docs/guides/repo-conventions.md`. Never leave an export at the repo root.

## Git conventions

- Commit messages: imperative mood, subject of 60 characters or fewer. The body explains why, not what. Use the `commit` skill message format (`type(scope)`, Why and What).
- Never amend pushed commits. Make a new commit to fix, and never force-push.
- Stage specific files. Never run `git add .` blindly.

## Markdown formatting

Before you write a markdown file, read `docs/guides/repo-conventions.md`. Prose lines stay at 200 characters or fewer.

## Agent hooks

Before you change a hook or `.claude/settings.json`, read `docs/guides/agent-hooks.md`. The list of every hook and skill is in `docs/guides/hooks-and-skills.md`.

## Agents

Implementation of a fully specified story task goes to the `python-implementer` agent. Second-opinion review goes to `code-reviewer`. Approval and commits stay with the main session. The agent
definitions of this repo live in `.claude/agents/`. `code-reviewer` is a user-level agent. The scaffold installer puts it in the user-level folder of Claude Code.

## No throwaway code in production folders

A quick POC or exploration always starts in `scratch/` first (see `scratch/SCRATCH.md`). It graduates to `src/` or `scripts/` only after it is proven, by the convergence rule documented there. This is
a hard requirement, not just an available option. Put a new script into the group folder of its domain under `scripts/` (see the "Layout" section of `SCRIPTS.md`).
