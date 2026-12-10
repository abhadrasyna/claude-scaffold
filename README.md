# claude-scaffold

A starter kit for a Python project that works with Claude Code and Copilot CLI. It holds the generic rules, hooks, skills, agents and checks of a working project, with no domain content. One script
installs it on Linux, macOS or Windows.

## What you get

| Part | Where it lands | What it is |
|---|---|---|
| Project files | the folder named by `target_repo` | `AGENTS.md`, `CONTEXT.md`, `SCRIPTS.md`, `.claude/` (settings, skills, agent, rules), `.github/` (Copilot CLI hooks and skills), `scripts/dev/`, `src/lib/logging/`, `tooling/`, `docs/`, empty `queries/`, `investigations/` and `knowledge/` folders, `tests/`, `requirements*.txt` and more |
| User-level rules | `claude_dir` (or `machine_dir`), and `copilot_dir` | a marked block in `CLAUDE.md` and in `copilot-instructions.md` with the working rules and the STE writing rules |
| User-level agent | `claude_dir/agents/` and `copilot_dir/agents/` | the read-only `code-reviewer` agent. The Copilot file is built from the Claude file, with Copilot frontmatter |

The file `INDEX.md` lists each hook and each script that the scaffold ships. The file `template/docs/guides/hooks-and-skills.md` explains each hook, skill, agent and check. After the install, you find
it in `docs/guides/` of the new project.

## Requirements

- Python 3.10 or later.
- Git.
- **Windows only:** Git for Windows. Claude Code runs the hooks in Git Bash. The installer warns when it cannot find Git.

## Install

1. Get the folder: `git clone` it, or unpack the zip file that you received.
2. Copy `scaffold.example.ini` to `scaffold.ini`. Edit the values (see "The configuration file").
3. Look at the plan first. This changes nothing:

   ```
   python install_scaffold.py --dry-run
   ```

4. Run the installation:

   ```
   python install_scaffold.py
   ```

On Windows, use `py install_scaffold.py` or `python install_scaffold.py` in PowerShell or in Git Bash. To pack the folder for a teammate on any system, run `python -m zipfile -c claude-scaffold.zip
claude-scaffold`.

## The configuration file (`scaffold.ini`)

| Key | Meaning | Default |
|---|---|---|
| `target_repo` | The folder of the new project. It is created when its parent exists. **Required.** | none |
| `project_name` | The name in the title of `AGENTS.md` and `CONTEXT.md`. | `my-project` |
| `python` | The Python (3.10+) that creates `.venv`. A full path works. | `python` |
| `claude_dir` | The Claude Code user folder. When empty, the installer uses `CLAUDE_CONFIG_DIR`, and then `~/.claude`. On Windows, that is `%USERPROFILE%\.claude`. | empty |
| `copilot_dir` | The Copilot CLI user folder. When empty, the installer uses `COPILOT_HOME`, and then `~/.copilot`. The folder must exist. When only one of `claude_dir` and `copilot_dir` exists, the installer skips the other. | empty |
| `user_level_scope` | `user` writes the rules block into `claude_dir` and `copilot_dir`. `machine` writes the Claude block into `machine_dir` for all users of the computer. The Copilot files still go into `copilot_dir`. `none` writes nothing outside the project. | `user` |
| `machine_dir` | Needed for `machine`. It needs administrator rights. | empty |
| `create_venv` | Create `.venv`, install `requirements-dev.txt`, write `.secrets.baseline` and run `pre-commit install`. | `true` |
| `git_init` | Run `git init` when the project has no `.git` folder. | `true` |

A path accepts `~`, `%VAR%`, `$VAR` and `${VAR}`. On Windows you can write `C:/work/repo` or `C:\work\repo`. You can override the scope on the command line: `--scope user|machine|none`.

## What the installer does and does not do

- It never overwrites a file in the project. A file that exists is reported as `skipped`. To get the new version of a file, move your file away and run the installer again.
- It generates `.claude/settings.json` and `.pre-commit-config.yaml` from `*.tmpl` files. It writes the correct `.venv` path for your system. On Windows it adds `"shell": "bash"` to each hook.
- It changes `CLAUDE.md` and `copilot-instructions.md` of the user folders only between their two marker lines. Your own text stays. A second run replaces the block and does not repeat it.
- It makes a `.bak-<time>` copy before it replaces a different `code-reviewer.md`.
- With `machine`, the agent still goes into `claude_dir`. This is a choice of the installer. The Claude Code documentation describes a machine-level agent folder, `<managed dir>/.claude/agents/`, but
  only the Linux path is stated. A managed agent also overrides the own `code-reviewer` of each person.
- It does not install Claude Code, Git or Python.

## After the install

1. Open `CONTEXT.md` and write what the project is. Keep it under 5,000 bytes.
2. Rename `src/app/` to the name of your package. Change the section `[mypy-src.app.*]` in `mypy.ini` to match.
3. Run `python scripts/dev/tasks.py all` (or `make all`) to check that lint, type check and tests pass.
4. Run `pre-commit run --all-files`, then make the first commit.
5. Start Claude Code in the project folder. It reminds you of the protocol and asks for `CONTEXT.md ✓`.

## Windows notes

- The hook commands use the Bash syntax `"$CLAUDE_PROJECT_DIR/.venv/Scripts/python.exe"`. They need Git Bash.
- `make` is not installed on Windows by default. Use `python scripts/dev/tasks.py <task>`. It does the same work.
- `.gitattributes` forces LF line endings, so the markdown checks do not fail on a CRLF checkout.
- The `/tmp` rule of `guard_bash.py` does not know the temporary folders of Windows. It does not block them.

## Test status

The installer has unit tests that run on any system and mock the platform: `pip install -r requirements-dev.txt`, then `python -m pytest`. They check the Windows paths, but the scaffold was built on
macOS. **Nobody has yet run the installer, the hooks or the pre-commit checks on a real Windows computer.** The first Windows user should run `--dry-run`, then the install, then `python
scripts/dev/tasks.py all` and `pre-commit run --all-files`, and report each failure.

## Not included

The `exchange` skill and the `deny_stop_cases.py` hook (two-model workflow with Copilot CLI), the `claude_discussion_record.py` hook (commits by itself), the status line wrapper, and all data-source
code of the source project.

## Layout of this folder

```
install_scaffold.py      the installer (standard library only)
scaffold.example.ini     the sample configuration
scaffold_lib/            config, paths, rendering and user-level merge code
template/                the files that go into the new project
user-level/              the rules block parts and the agent for the user folder
tests/                   tests of the installer and content checks of the scaffold
```
