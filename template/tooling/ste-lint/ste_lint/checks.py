"""The STE checks: sentence length, passive, punctuation, abbreviations, word choice."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ste_lint.data import (
    BE_FORMS,
    CONTRACTION_ENDINGS,
    HTML_ENTITY_NAMES,
    IRREGULAR_PARTICIPLES,
    LATIN_ABBREVIATIONS,
    NOT_PARTICIPLES,
    PREFERRED_WORDS,
    UNITS,
)
from ste_lint.text import Line, Sentence, extract_prose, split_sentences

MAX_WORDS = 25

_PAREN = re.compile(r"\([^()]*\)")
_HTML_ENTITY = re.compile(r"&(?:" + "|".join(HTML_ENTITY_NAMES) + r"|#\d+|#[xX][0-9A-Fa-f]+);")
_NUMBER = re.compile(r"^[+-]?\d[\d.,]*$")
_WORD = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)?")
_APOS = "'’"
_CONTRACTION = re.compile(
    r"\b[A-Za-z]+(?:" + "|".join(re.escape(e).replace("'", "['’]") for e in CONTRACTION_ENDINGS) + r")\b",
    re.IGNORECASE,
)
_LATIN = re.compile(
    r"(?<![\w.])(?:" + "|".join(re.escape(a).replace(r"\ ", r"\s+") for a in LATIN_ABBREVIATIONS) + r")",
    re.IGNORECASE,
)
_PREFERRED = re.compile(
    r"\b(?:"
    + "|".join(re.escape(k).replace(r"\ ", r"\s+") for k in sorted(PREFERRED_WORDS, key=len, reverse=True))
    + r")\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Finding:
    """One lint finding: the 1-based line, the code and a message."""

    line: int
    code: str
    message: str


def count_words(sentence: str) -> int:
    """Count words; a parenthetical block and a number with its unit count as one word each."""
    text = _PAREN.sub(" X ", sentence)
    tokens = [t for t in text.split() if any(c.isalnum() for c in t)]
    count = 0
    index = 0
    while index < len(tokens):
        count += 1
        nxt = tokens[index + 1].strip(".,;:!?)\"'").lower() if index + 1 < len(tokens) else ""
        if _NUMBER.match(tokens[index].strip("(")) and nxt in UNITS:
            index += 1
        index += 1
    return count


def _check_length(sentence: Sentence) -> list[Finding]:
    words = count_words(sentence.text)
    if words <= MAX_WORDS:
        return []
    msg = f"long-sentence: {words} words, the guide is {MAX_WORDS} or fewer"
    return [Finding(sentence.number, "STE001", msg)]


def _is_participle(word: str) -> bool:
    if word in IRREGULAR_PARTICIPLES:
        return True
    return len(word) >= 4 and word.endswith("ed") and word not in NOT_PARTICIPLES


def _check_passive(sentence: Sentence) -> list[Finding]:
    words = [w.lower() for w in _WORD.findall(sentence.text)]
    for index, word in enumerate(words):
        if word not in BE_FORMS:
            continue
        if any(_is_participle(w) for w in words[index + 1 : index + 3]):
            msg = "passive: possible passive voice (a few adjective uses are false positives)"
            return [Finding(sentence.number, "STE002", msg)]
    return []


def _check_line(line: Line) -> list[Finding]:
    found: list[Finding] = []
    for _ in range(_HTML_ENTITY.sub("", line.text).count(";")):
        found.append(Finding(line.number, "STE003", "semicolon: write two sentences"))
    for match in _CONTRACTION.finditer(line.text):
        found.append(Finding(line.number, "STE004", f"contraction: write the full form of '{match.group(0)}'"))
    for match in _LATIN.finditer(line.text):
        found.append(Finding(line.number, "STE005", f"latin-abbreviation: replace '{match.group(0)}' with English"))
    for match in _PREFERRED.finditer(line.text):
        key = " ".join(match.group(0).lower().split())
        found.append(Finding(line.number, "STE006", f"preferred-word: use '{PREFERRED_WORDS[key]}' not '{key}'"))
    return found


def lint_text(text: str) -> list[Finding]:
    """Return the STE findings for a markdown text, sorted by line."""
    lines = extract_prose(text)
    findings: list[Finding] = []
    for sentence in split_sentences(lines):
        findings.extend(_check_length(sentence))
        findings.extend(_check_passive(sentence))
    for line in lines:
        findings.extend(_check_line(line))
    return sorted(findings, key=lambda f: (f.line, f.code))
