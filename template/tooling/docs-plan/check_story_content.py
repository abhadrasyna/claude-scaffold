"""Check the *content* of ``docs/plan/`` story folders. See ``docs/plan/README.md`` §Conventions.

``check_story_structure.py`` checks which files exist; this checks what is written in them.

* ``error`` — leftover template placeholders; a task with no spec (or a spec with no task); an
  unticked task whose spec lacks a files header, a tests/verify header or a commit line.
* ``warn``  — a ticked task with those same spec gaps, a step or done-when line that repeats its
  task title, generic test names, a ticked task whose SHA does not resolve, an oversized story,
  a paragraph repeated verbatim across two files of one folder.

Modes (same as ``check_story_structure.py``):
    --all         audit every folder under docs/plan/; exits 1 only on ``error`` findings
    --staged      check folders with staged changes (pre-commit); exits 1 only on ``error`` findings
    <paths...>    check the folders those paths belong to; any finding exits 1
"""

from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))  # tooling/docs-plan has a hyphen: not a package
import check_story_structure as css  # noqa: E402
from check_story_structure import Finding  # noqa: E402

PLACEHOLDERS = ("<Story title>", "<ID-1>", "<path>", "<step>", "SHA: <—>")
GENERIC_TEST_RE = re.compile(r"\btest_(?:happy_path|error_path|edge_case)\b")
ID_PAT = r"[A-Z][A-Z0-9]*-\d+[a-z]?"
TASK_RE = re.compile(rf"^\s*-\s*\[([ xX~])\]\s+\*\*({ID_PAT})\*\*\s*[—–-]*\s*(.*)$")
DONE_RE = re.compile(rf"^\s*[-*]\s+\*\*({ID_PAT})\*\*\s*[—–-]+\s*(.*)$")
SPEC_HEAD_RE = re.compile(rf"^##\s+({ID_PAT})\b")
FENCE_RE = re.compile(r"^\s*(?:```|~~~)")
INLINE_RE = re.compile(r"`[^`\n]*`")
SHA_RE = re.compile(r"SHA:\s*([0-9a-f]{7,40})\b")
BOLD_HEADER_RE = re.compile(r"^\*\*\w")

SPEC_HEADERS = (
    ("a files header", re.compile(r"^\*\*Files\b")),
    ("a Verify line", re.compile(r"^\*\*Verify:\*\*")),
    ("a Commit line", re.compile(r"^\*\*Commit:\*\*")),
)
SIMILARITY = 0.8
MAX_OPEN_TASKS = 10
MAX_SPEC_LINES = 60
MAX_STORIES_WORDS = 2000
MIN_REPEAT_WORDS = 15


@dataclass(frozen=True)
class Task:
    """One checkbox line of ``tasks.md``."""

    id: str
    ticked: bool
    title: str
    sha: str  # the raw text after ``SHA:`` ("" if absent)


# --- parsing (pure) -------------------------------------------------------------------------


def strip_code(text: str, inline: bool = True) -> str:
    """Drop fenced blocks and (by default) inline code spans."""
    out: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if FENCE_RE.match(line):
            in_fence = not in_fence
        elif not in_fence:
            out.append(INLINE_RE.sub("", line) if inline else line)
    return "\n".join(out)


def parse_tasks(tasks_text: str) -> list[Task]:
    """Parse checkbox task lines, joining wrapped continuation lines."""
    entries: list[list[str]] = []
    open_entry = False  # True while wrapped continuation lines may still attach
    for line in strip_code(tasks_text, inline=False).splitlines():
        match = TASK_RE.match(line)
        if match:
            entries.append([match.group(1), match.group(2), match.group(3)])
            open_entry = True
        elif open_entry and line.strip() and not line.startswith(("#", "-")):
            entries[-1][2] += " " + line.strip()
        else:
            open_entry = False
    return [_task_from(e) for e in entries]


def _task_from(entry: list[str]) -> Task:
    """Build a Task from ``[box, id, rest-of-line]``."""
    box, task_id, rest = entry
    sha = re.search(r"SHA:\s*(\S+)", rest)
    return Task(task_id, box in "xX", rest.split("|")[0].strip(), sha.group(1) if sha else "")


def parse_task_ids(tasks_text: str) -> list[str]:
    """Task ids from checkbox lines only (``DM-12b`` style suffixes allowed)."""
    return [t.id for t in parse_tasks(tasks_text)]


def parse_task_titles(tasks_text: str) -> dict[str, str]:
    """Map task id -> title (text before the first ``|`` field)."""
    return {t.id: t.title for t in parse_tasks(tasks_text)}


def parse_specs(stories_text: str) -> dict[str, list[str]]:
    """Map task id -> the lines of its ``## <ID>`` section (fenced headings are ignored)."""
    specs: dict[str, list[str]] = {}
    current: list[str] | None = None
    in_fence = False
    for line in stories_text.splitlines():
        if FENCE_RE.match(line):
            in_fence = not in_fence
        head = None if in_fence else SPEC_HEAD_RE.match(line)
        if head:
            current = specs.setdefault(head.group(1), [])
        elif not in_fence and line.startswith("## "):
            current = None
        elif current is not None:
            current.append(line)
    return specs


def section_lines(body: list[str], header: re.Pattern[str]) -> list[str]:
    """Lines from the first one matching ``header`` up to the next bold ``**Header`` line."""
    out: list[str] = []
    for line in strip_code("\n".join(body), inline=False).splitlines():
        if out and BOLD_HEADER_RE.match(line):
            break
        if out or header.match(line):
            out.append(line)
    return out


def done_when_lines(tasks_text: str) -> dict[str, str]:
    """Map task id -> its ``## Story done when`` criterion text."""
    out: dict[str, str] = {}
    in_section = False
    for line in strip_code(tasks_text, inline=False).splitlines():
        if line.startswith("## "):
            in_section = line.lower().startswith("## story done when")
        match = DONE_RE.match(line) if in_section else None
        if match:
            out[match.group(1)] = match.group(2)
    return out


def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def similar(a: str, b: str) -> bool:
    """True when two texts match after normalisation (difflib ratio above 0.8)."""
    return SequenceMatcher(None, _norm(a), _norm(b)).ratio() > SIMILARITY


# --- checks (pure; each returns findings with message text starting at `where`) --------------


def check_placeholders(files: dict[str, str], where: str) -> list[Finding]:
    """1. error: leftover template placeholders outside code."""
    out: list[Finding] = []
    for name, text in files.items():
        prose = strip_code(text)
        for literal in PLACEHOLDERS:
            if literal in prose:
                out.append(Finding("error", f"{where}{name}: template placeholder '{literal}' left in"))
    return out


def check_task_spec_match(tasks_text: str, stories_text: str, where: str) -> list[Finding]:
    """2. error: a task with no ``## <ID>`` spec, or a spec with no task."""
    ids, specs = parse_task_ids(tasks_text), parse_specs(stories_text)
    out = [Finding("error", f"{where}task {i} has no '## {i}' spec in stories.md") for i in ids if i not in specs]
    out += [
        Finding("error", f"{where}stories.md: '## {i}' has no task line in tasks.md") for i in specs if i not in ids
    ]
    return out


def check_spec_headers(tasks_text: str, stories_text: str, where: str) -> list[Finding]:
    """3. missing files/tests/commit lines: error if the task is open, warn if ticked.

    A task whose line says "not designed" is exempt: it is a design placeholder with no spec yet.
    """
    ticked = {t.id: t.ticked for t in parse_tasks(tasks_text)}
    titles = parse_task_titles(tasks_text)
    out: list[Finding] = []
    for spec_id, body in parse_specs(stories_text).items():
        if "not designed" in titles.get(spec_id, "").lower():
            continue
        lines = strip_code("\n".join(body), inline=False).splitlines()
        level = "warn" if ticked.get(spec_id) else "error"
        for label, regex in SPEC_HEADERS:
            if not any(regex.match(line) for line in lines):
                out.append(Finding(level, f"{where}{spec_id}: spec lacks {label}"))
    return out


def check_title_repeats(tasks_text: str, stories_text: str, where: str) -> list[Finding]:
    """4. warn: a step or done-when line that restates its task title."""
    titles, out = parse_task_titles(tasks_text), []
    for spec_id, body in parse_specs(stories_text).items():
        for step in _steps(body):
            if spec_id in titles and similar(step, titles[spec_id]):
                out.append(Finding("warn", f"{where}{spec_id}: step repeats the task title: '{step[:60]}'"))
    for task_id, line in done_when_lines(tasks_text).items():
        if task_id in titles and similar(line, titles[task_id]):
            out.append(Finding("warn", f"{where}{task_id}: 'Story done when' line repeats the task title"))
    return out


def _steps(body: list[str]) -> list[str]:
    """Numbered steps of the spec's 'What to implement' section."""
    section = section_lines(body, re.compile(r"^\*\*What to implement"))
    return [m.group(1) for line in section if (m := re.match(r"^\s*\d+\.\s+(.*)$", line))]


def check_generic_tests(stories_text: str, where: str) -> list[Finding]:
    """5. warn: generic test names in a spec's Tests section."""
    out: list[Finding] = []
    for spec_id, body in parse_specs(stories_text).items():
        section = "\n".join(section_lines(body, re.compile(r"^\*\*Tests\b")))
        names = sorted(set(GENERIC_TEST_RE.findall(section)))
        if names:
            out.append(Finding("warn", f"{where}{spec_id}: generic test names {', '.join(names)}"))
    return out


def check_shas(tasks_text: str, resolver: Callable[[str], bool], where: str) -> list[Finding]:
    """6. warn: a ticked task whose SHA is missing or does not resolve."""
    out: list[Finding] = []
    for task in (t for t in parse_tasks(tasks_text) if t.ticked):
        match = SHA_RE.match(f"SHA: {task.sha}")
        if not match:
            out.append(Finding("warn", f"{where}{task.id}: ticked but SHA is '{task.sha or 'absent'}'"))
        elif not resolver(match.group(1)):
            out.append(Finding("warn", f"{where}{task.id}: SHA {match.group(1)} does not resolve"))
    return out


def check_size(tasks_text: str, stories_text: str, where: str) -> list[Finding]:
    """7. warn: too many open tasks, a long spec, or a long stories.md."""
    out: list[Finding] = []
    open_count = sum(1 for t in parse_tasks(tasks_text) if not t.ticked)
    if open_count > MAX_OPEN_TASKS:
        out.append(Finding("warn", f"{where}{open_count} open tasks (max {MAX_OPEN_TASKS}) — split or make an epic"))
    for spec_id, body in parse_specs(stories_text).items():
        if len(body) > MAX_SPEC_LINES:
            out.append(
                Finding("warn", f"{where}{spec_id}: spec is {len(body)} lines (max {MAX_SPEC_LINES}) — split it")
            )
    words = len(stories_text.split())
    if words > MAX_STORIES_WORDS:
        out.append(
            Finding("warn", f"{where}stories.md is {words} words (max {MAX_STORIES_WORDS}) — split or make an epic")
        )
    return out


def paragraphs(text: str) -> list[str]:
    """Whitespace-normalised prose paragraphs worth comparing across files (check 8)."""
    text = strip_code(text, inline=False)
    text = re.split(r"^##\s+After each task\b.*$", text, flags=re.M)[0]
    blocks = [b for b in re.split(r"\n\s*\n", text) if b.strip()]
    keep = [b for b in blocks if _comparable(b)]
    return [" ".join(b.split()) for b in keep if len(b.split()) >= MIN_REPEAT_WORDS]


def _comparable(block: str) -> bool:
    """False for blockquotes, task lines, done-when lines, headings, tables and comments."""
    lines = [ln for ln in block.splitlines() if ln.strip()]
    skip = (">", "#", "|", "<!--")
    return not any(ln.lstrip().startswith(skip) or TASK_RE.match(ln) or DONE_RE.match(ln) for ln in lines)


def check_repeats(files: dict[str, str], where: str) -> list[Finding]:
    """8. warn: a 15+ word paragraph appearing verbatim in two files of the folder."""
    seen: dict[str, list[str]] = {}
    for name, text in files.items():
        for para in dict.fromkeys(paragraphs(text)):
            seen.setdefault(para, []).append(name)
    return [
        Finding("warn", f"{where}paragraph repeated in {' and '.join(names)}: '{para[:60]}…'")
        for para, names in seen.items()
        if len(names) > 1
    ]


# --- folder wiring --------------------------------------------------------------------------


def git_resolves(sha: str) -> bool:
    """True if ``sha`` names a commit in this repo."""
    try:
        result = subprocess.run(["git", "cat-file", "-e", f"{sha}^{{commit}}"], cwd=css.REPO_ROOT, capture_output=True)
    except FileNotFoundError:  # git is not installed: report as unresolved rather than crash
        return False
    return result.returncode == 0


def _first_text(folder: Path, *patterns: str) -> str:
    """Text of the first file in ``folder`` matching any glob pattern, else empty."""
    for pattern in patterns:
        for path in sorted(folder.glob(pattern)):
            return path.read_text(encoding="utf-8")
    return ""


def check_story(folder: Path, sha_resolver: Callable[[str], bool] = git_resolves) -> list[Finding]:
    """All eight content checks for one leaf story folder."""
    where = f"{css._rel(folder)}/: "
    files = {p.name: p.read_text(encoding="utf-8") for p in sorted(folder.glob("*.md"))}
    tasks = _first_text(folder, "tasks.md", "*_tasks.md")
    stories = _first_text(folder, "stories.md", "*_stories.md")
    return [
        *check_placeholders(files, where),
        *check_task_spec_match(tasks, stories, where),
        *check_spec_headers(tasks, stories, where),
        *check_title_repeats(tasks, stories, where),
        *check_generic_tests(stories, where),
        *check_shas(tasks, sha_resolver, where),
        *check_size(tasks, stories, where),
        *check_repeats(files, where),
    ]


def story_folders(folder: Path) -> list[Path]:
    """The leaf story folders under a plan folder (itself, or an epic's sub-stories)."""
    if not folder.is_dir():  # a staged top-level file (docs/plan/README.md) or a deleted folder
        return []
    if css.is_story_folder(folder):
        return [folder]
    return css._story_subfolders(folder)


def _select_folders(argv: list[str]) -> list[Path]:
    if "--all" in argv:
        return css._all_folders()
    if "--staged" in argv:
        return css._staged_folders()
    return css._folders_for_paths([a for a in argv if not a.startswith("--")])


def main(argv: list[str], sha_resolver: Callable[[str], bool] = git_resolves) -> int:
    """Run the content check; exit rules are in the module docstring."""
    unknown = [a for a in argv if a.startswith("--") and a not in ("--all", "--staged")]
    if unknown:
        print(f"unknown option(s): {' '.join(unknown)}; use --all, --staged or folder paths")
        return 2
    gated = "--all" in argv or "--staged" in argv
    findings: list[Finding] = []
    for plan in _select_folders(argv):
        for story in story_folders(plan):
            found = check_story(story, sha_resolver)
            findings.extend(found)
            errors = sum(f.level == "error" for f in found)
            print(f"== {css._rel(story)}/ ({errors} error, {len(found) - errors} warn)")
            for finding in found:
                print(f"{finding.level.upper()}: {finding.message}")
    errors = sum(f.level == "error" for f in findings)
    if findings:
        print(f"\n{len(findings)} story-content issue(s) ({errors} error). See docs/plan/README.md §Conventions.")
    return 1 if errors or (findings and not gated) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
