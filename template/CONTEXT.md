# CONTEXT.md

> A router, edited in place and never appended to. Read it before you write any code and state `CONTEXT.md ✓` in your first response. It holds links and one-line summaries only. Task status lives in
> each `tasks.md`. Size limit: 5,000 bytes.

## What this repo is

{{PROJECT_NAME}}: write two or three sentences here. Name the package, the goal and the commands that run the tests, the linter and the type check (`make test`, `make lint`, `make typecheck`).

## Where to look (load only when the task needs it)

- **Scripts and CLIs:** `SCRIPTS.md` is the registry of every CLI under `scripts/`. Read its "Layout" section and then one entry. Load it before you write a new script.
- **Knowledge:** `knowledge/README.md` indexes the durable findings, one line each.
- **Library code:** `src/` holds the libraries. Read the docstring of a package and the tests in `tests/unit/<package>/`.
- **Guides:** `docs/guides/` (`agent-hooks.md`, `story-planning.md`, `repo-conventions.md`, `hooks-and-skills.md`).
- **Agents, skills and rules:** `.claude/agents/`, `.claude/skills/` and `.claude/rules/terse-style.md`.
- **Hooks and linters:** `scripts/dev/hooks/`, `.claude/settings.json` and `tooling/ste-lint/`.
- **Data:** `data/` (raw fetches) and `output/` (processed results) are gitignored. An export or a HAR file never stays at the repo root.

## Plans (`docs/plan/`)

The status of each task is in the `tasks.md` of the story. Start from `docs/plan/README.md` "Working a story".

## Current Constraints

- No network calls in tests.
- Credentials come from the environment or a secrets manager, never from files in the repo.

## Pre-Task Protocol

See `AGENTS.md` for the Step 1–5 protocol this project follows.
