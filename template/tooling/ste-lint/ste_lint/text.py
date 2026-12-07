"""Prose extraction and sentence splitting for markdown text."""

from __future__ import annotations

import re
from dataclasses import dataclass

_FENCE = re.compile(r"^\s*(```|~~~)")
_HEADING = re.compile(r"^(\s{0,3})(#{1,6})(?=\s|$)")
_LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")
_INLINE_CODE = re.compile(r"`[^`\n]*`")
_LINK_TARGET = re.compile(r"(?<=\])\([^)\n]*\)")
_BARE_URL = re.compile(r"https?://[^\s<>)]*[^\s<>).,;:!?]")
_TEMPLATE_TAG = re.compile(r"\{\{.*?\}\}")
_HTML_TAG = re.compile(r"<[^<>\n]*>")
_NO_SPLIT = {"e.g.", "i.e.", "etc.", "no.", "viz."}
_END_TRAIL = "\"')]"


@dataclass(frozen=True)
class Line:
    """One prose line: its 1-based number in the source and its cleaned text."""

    number: int
    text: str
    is_heading: bool = False


@dataclass(frozen=True)
class Sentence:
    """One sentence: the 1-based number of its first line and its text."""

    number: int
    text: str


def _blank(match: re.Match[str]) -> str:
    return " " * len(match.group(0))


def _strip_comments(line: str, in_comment: bool) -> tuple[str, bool]:
    """Blank HTML comment text in a line; return the line and the open-comment state."""
    out: list[str] = []
    pos = 0
    while pos < len(line):
        if in_comment:
            end = line.find("-->", pos)
            if end == -1:
                out.append(" " * (len(line) - pos))
                return "".join(out), True
            out.append(" " * (end + 3 - pos))
            pos, in_comment = end + 3, False
        else:
            start = line.find("<!--", pos)
            if start == -1:
                out.append(line[pos:])
                break
            out.append(line[pos:start])
            pos, in_comment = start, True
    return "".join(out), in_comment


def _blank_inline(line: str) -> str:
    """Replace inline code, link targets, bare URLs and tags with spaces."""
    for pattern in (_INLINE_CODE, _LINK_TARGET, _BARE_URL, _TEMPLATE_TAG, _HTML_TAG):
        line = pattern.sub(_blank, line)
    return line


def _front_matter_end(lines: list[str]) -> int:
    """Return the index of the closing `---` line, or -1 when there is no front matter."""
    if not lines or lines[0].strip() != "---":
        return -1
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return index
    return -1


def _is_indented_code(raw: str) -> bool:
    return raw.startswith("    ") or raw.startswith("\t")


def extract_prose(text: str) -> list[Line]:
    """Return the prose lines of a markdown text, with code blanked and columns kept."""
    raw_lines = text.splitlines()
    skip_until = _front_matter_end(raw_lines)
    result: list[Line] = []
    in_fence = False
    in_comment = False
    prev_blank = True  # a blank line (or file start) allows an indented code block
    prev_code = False
    in_list = False
    for index, raw in enumerate(raw_lines):
        if index <= skip_until:
            continue
        if _FENCE.match(raw):
            in_fence = not in_fence
            prev_blank, prev_code = False, True
            continue
        if in_fence:
            continue
        cleaned, in_comment = _strip_comments(raw, in_comment)
        blank = not cleaned.strip()
        if blank:
            prev_blank, prev_code = True, False
            continue
        if _is_indented_code(raw) and (prev_blank or prev_code) and not in_list:
            prev_blank, prev_code = False, True
            continue
        in_list = (
            bool(_LIST_ITEM.match(cleaned)) or (in_list and not prev_blank) or (in_list and _is_indented_code(raw))
        )
        prev_blank, prev_code = False, False
        if cleaned.lstrip().startswith("|"):
            continue
        is_heading = bool(_HEADING.match(cleaned))
        cleaned = _HEADING.sub(lambda m: m.group(1) + " " * len(m.group(2)), cleaned)
        cleaned = _blank_inline(cleaned)
        if cleaned.strip():
            result.append(Line(index + 1, cleaned, is_heading))
    return result


def _ends_sentence(token: str) -> bool:
    core = token.rstrip(_END_TRAIL)
    if not core or core[-1] not in ".?!":
        return False
    if core.lower() in _NO_SPLIT:
        return False
    return not re.fullmatch(r"\d+\.", core)


def split_sentences(lines: list[Line]) -> list[Sentence]:
    """Split prose lines into sentences; each keeps the number of its first line."""
    sentences: list[Sentence] = []
    words: list[str] = []
    first = 0
    prev_number = -1
    prev_heading = False

    def flush() -> None:
        nonlocal words
        if words:
            sentences.append(Sentence(first, " ".join(words)))
        words = []

    for line in lines:
        body = line.text
        item = _LIST_ITEM.match(body)
        if item or line.is_heading or prev_heading or line.number != prev_number + 1:
            flush()
        if item:
            body = body[item.end() :]
        prev_number = line.number
        prev_heading = line.is_heading
        for token in body.split():
            if not words:
                first = line.number
            words.append(token)
            if _ends_sentence(token):
                flush()
    flush()
    return sentences
