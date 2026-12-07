"""Tool-neutral PreToolUse hook for Bash (Claude Code and Copilot CLI): ask before commands that rewrite files behind the Edit/Write tools (CG-4).

Wired in by ``.claude/settings.json``. Reads the hook JSON on stdin and, only when a guarded pattern is found, prints a ``permissionDecision: ask`` payload. Guarded patterns:

* ``sed -i`` / ``sed --in-place`` (including the macOS ``sed -i ''`` form);
* ``python -c`` / ``python - <<`` code that writes a file (``open(..., 'w')``, ``.write_text(``, ``.write(``, ``shutil.``, ``os.rename/replace``);
* ``cat >``, ``cat >>`` and ``tee`` into a repo file (a redirect into ``logs/`` is the commit skill's documented pattern and stays allowed);
* any redirect or ``-o`` / ``--output`` path under ``/tmp`` or ``/private/tmp`` (the repo rule: never write to /tmp).

Allowing prints nothing. Malformed input fails open (prints nothing, exit 0) so a hook bug never blocks a session. ``print`` is the hook output contract.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import sys
from pathlib import Path, PurePosixPath
from typing import Any, NamedTuple

if __package__ in (None, ""):  # run as a script by the hook: sys.path[0] is this directory
    from payload import HookPayload, PayloadError, find_project_dir, log_hook_call, parse_payload
else:
    from scripts.dev.hooks.payload import HookPayload, PayloadError, find_project_dir, log_hook_call, parse_payload


class Decision(NamedTuple):
    """Outcome of :func:`decide`: ``action`` is ``"allow"`` or ``"ask"``; ``reason`` is empty when allowing."""

    action: str
    reason: str


ALLOW = Decision("allow", "")

_HEREDOC = re.compile(r"<<(?!<)-?\s*(['\"]?)([A-Za-z_]\w*)\1")
_SEGMENT_BREAKS = {";", ";;", "&", "&&", "|", "||", "|&", "(", ")"}
_OUTPUT_REDIRECTS = {">", ">>", ">|", "&>", "&>>"}
_PYTHON_NAME = re.compile(r"python(\d+(\.\d+)?)?$")
_TMP_PATH = re.compile(r"(/private)?/tmp(/|$)")
_PY_WRITE = re.compile(
    r"open\([^)]*?,\s*(mode\s*=\s*)?['\"][^'\"]*[wax][^'\"]*['\"]"
    r"|\.write_text\(|\.write_bytes\("
    r"|(?<!stdout)(?<!stderr)\.write\("
    r"|\bshutil\.\w+\("
    r"|\bos\.(rename|replace)\("
)
_FALLBACK_TMP = re.compile(r"(>>?|\s-o|\s--output(=|\s+)|\btee\b[^\n;&|]*)\s*['\"]?(/private)?/tmp(/|\b)")


class _Segment(NamedTuple):
    words: list[str]
    redirects: list[str]


def _split_heredocs(command: str) -> tuple[str, list[str]]:
    """Return ``(command without heredoc markers and bodies, [heredoc bodies])``."""
    kept: list[str] = []
    bodies: list[str] = []
    pending: list[str] = []
    current: list[str] = []
    for line in command.split("\n"):
        if pending:
            if line.strip() == pending[0]:
                pending.pop(0)
                bodies.append("\n".join(current))
                current = []
            else:
                current.append(line)
            continue
        pending = [m.group(2) for m in _HEREDOC.finditer(line)]
        kept.append(_HEREDOC.sub("", line))
    if pending:  # unterminated heredoc: treat what we collected as its body
        bodies.append("\n".join(current))
    return "\n".join(kept), bodies


def _segments(text: str) -> list[_Segment]:
    """Tokenise ``text`` with shlex and split it into simple commands; raises ``ValueError`` on bad quoting."""
    lexer = shlex.shlex(text.replace("\n", " ; "), posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    segments: list[_Segment] = []
    words: list[str] = []
    redirects: list[str] = []
    tokens = list(lexer)
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in _SEGMENT_BREAKS:
            segments.append(_Segment(words, redirects))
            words, redirects = [], []
        elif tok and tok[0] in "<>&" and set(tok) <= set("<>&|"):
            if tok in _OUTPUT_REDIRECTS and i + 1 < len(tokens):
                redirects.append(tokens[i + 1])
            i += 1  # the operand (file, descriptor or here-string) is not a command word
        else:
            words.append(tok)
        i += 1
    segments.append(_Segment(words, redirects))
    return [s for s in segments if s.words or s.redirects]


def split_command(command: str) -> list[list[str]]:
    """Return the words of each simple command in ``command`` (heredoc bodies dropped); raises ``ValueError`` on bad quoting."""
    text, _ = _split_heredocs(command.replace("\\\n", " "))
    return [_skip_env(s.words) for s in _segments(text) if s.words]


def _skip_env(words: list[str]) -> list[str]:
    """Drop leading ``NAME=value`` assignments."""
    i = 0
    while i < len(words) and re.match(r"[A-Za-z_]\w*=", words[i]):
        i += 1
    return words[i:]


def _is_sed_in_place(words: list[str]) -> bool:
    return any(
        w.startswith("--in-place") or re.fullmatch(r"-[A-Za-z]*i[A-Za-z]*\S*", w)
        for w in words[1:]
        if w.startswith("-") and w != "--"
    )


def _is_logs_path(target: str) -> bool:
    return target.startswith("logs/") or "/logs/" in target


def _is_ignorable(target: str) -> bool:
    return target.startswith("/dev/")


def _ask(rule: str, alternative: str) -> Decision:
    return Decision("ask", f"{rule}: {alternative}")


def _tmp_decision(rule_detail: str) -> Decision:
    return _ask(
        f"repo rule 'never write to /tmp' ({rule_detail})",
        "write under the repo (scratch/, data/, logs/) or use pytest's tmp_path instead",
    )


def _python_code(words: list[str], bodies: list[str]) -> str:
    code = [words[i + 1] for i, w in enumerate(words[:-1]) if w == "-c"]
    if "-c" not in words and not any(w.endswith(".py") for w in words[1:]):
        code.extend(bodies)
    return "\n".join(code)


def _decide_segment(segment: _Segment, bodies: list[str]) -> Decision:
    words = _skip_env(segment.words)
    name = PurePosixPath(words[0]).name if words else ""
    for target in segment.redirects:
        if _TMP_PATH.match(target):
            return _tmp_decision(f"redirect to {target}")
    for i, w in enumerate(words):
        value = (
            w.split("=", 1)[1]
            if w.startswith("--output=")
            else (
                words[i + 1] if w in ("-o", "--output") and i + 1 < len(words) else w[2:] if w.startswith("-o/") else ""
            )
        )
        if value and _TMP_PATH.match(value):
            return _tmp_decision(f"output path {value}")
    if name == "sed" and _is_sed_in_place(words):
        return _ask(
            "sed -i rewrites files in place (and differs between macOS and GNU)", "use the Edit tool for the change"
        )
    if _PYTHON_NAME.match(name) and _PY_WRITE.search(_python_code(words, bodies)):
        return _ask(
            "inline python that writes a file",
            "use the Edit/Write tool, or a script under scripts/ (AGENTS.md 'No throwaway code')",
        )
    if name == "cat":
        for target in segment.redirects:
            if not (_is_logs_path(target) or _is_ignorable(target)):
                return _ask(f"cat > {target} writes a file by shell redirect", "use the Write tool (or Edit to append)")
    if name == "tee":
        for target in (w for w in words[1:] if not w.startswith("-")):
            if _TMP_PATH.match(target):
                return _tmp_decision(f"tee {target}")
            if not (_is_logs_path(target) or _is_ignorable(target)):
                return _ask(f"tee {target} writes a file", "use the Write tool")
    return ALLOW


def _decide_fallback(command: str) -> Decision:
    """Regex-only decision for commands shlex cannot tokenise."""
    if _FALLBACK_TMP.search(command):
        return _tmp_decision("output under /tmp")
    if re.search(r"(^|[;&|(\s])sed\s[^;&|\n]*\s(-[A-Za-z]*i\b|--in-place)", command):
        return _ask("sed -i rewrites files in place", "use the Edit tool for the change")
    if re.search(r"\bcat\s*>>?\s*[^\s&|;]*(?<!/dev/null)", command) and not re.search(
        r"\bcat\s*>>?\s*\S*logs/", command
    ):
        return _ask("cat > writes a file by shell redirect", "use the Write tool (or Edit to append)")
    return ALLOW


def decide(command: str) -> Decision:
    """Return ``ask`` (with a reason) if ``command`` hits a guarded pattern, else allow."""
    text, bodies = _split_heredocs(command)
    try:
        segments = _segments(text)
    except ValueError:
        return _decide_fallback(command)
    for segment in segments:
        decision = _decide_segment(segment, bodies)
        if decision.action != "allow":
            return decision
    return ALLOW


def _ask_output(reason: str, copilot_native: bool) -> dict[str, Any]:
    """Return the ask JSON: top-level for a Copilot-native payload, ``hookSpecificOutput`` otherwise."""
    if copilot_native:
        return {"permissionDecision": "ask", "permissionDecisionReason": reason}
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": reason,
        }
    }


def main() -> int:
    """Read the hook JSON from stdin; print an ``ask`` payload only for guarded commands. Always exits 0."""
    try:
        raw = sys.stdin.read()
        cwd = Path.cwd()
    except (ValueError, OSError):
        return 0  # fail open: unreadable stdin or a missing cwd must not break the session
    try:
        payload: HookPayload | None = parse_payload(raw, os.environ, cwd)
    except PayloadError:
        payload = None  # fail open: a malformed hook payload must not break the session
    root = payload.project_dir if payload else find_project_dir(os.environ, cwd)
    log_hook_call("guard_bash", raw, payload, os.environ, root)
    if payload is None or payload.tool_name != "Bash" or payload.command is None:
        return 0
    decision = decide(payload.command)
    if decision.action == "ask":
        print(json.dumps(_ask_output(decision.reason, payload.copilot_native)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
