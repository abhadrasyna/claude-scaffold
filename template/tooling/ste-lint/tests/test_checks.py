"""Tests for the STE checks."""

from __future__ import annotations

from ste_lint.checks import Finding, count_words, lint_text


def _codes(text: str) -> list[str]:
    return [f.code for f in lint_text(text)]


def test_long_sentence_flagged() -> None:
    assert _codes(" ".join(["word"] * 26) + ".") == ["STE001"]
    assert _codes(" ".join(["word"] * 25) + ".") == []


def test_unit_and_number_count_as_one_word() -> None:
    sentence = " ".join(["10 mA"] * 5 + ["word"] * 20) + "."
    assert len(sentence.split()) == 30
    assert count_words(sentence) == 25
    assert "STE001" not in _codes(sentence)


def test_parenthetical_counts_as_one_word() -> None:
    assert count_words("Use it (see the long note here) now.") == 4


def test_passive_flagged() -> None:
    assert _codes("The valve is adjusted.") == ["STE002"]
    assert _codes("Adjust the valve.") == []


def test_passive_short_participle() -> None:
    assert _codes("The tool is used daily.") == ["STE002"]
    assert _codes("The file is written.") == ["STE002"]
    assert _codes("You need the seed.") == []


def test_semicolon_ignores_html_entities() -> None:
    assert "STE003" not in _codes("Use&nbsp;this and &mdash; that. Also &#123; and &#x1F; here.")
    assert _codes("Use&nbsp;this; stop.").count("STE003") == 1


def test_semicolon_after_unknown_entity_is_flagged() -> None:
    assert _codes("AT&T; then go.").count("STE003") == 1
    assert _codes("a &b; c").count("STE003") == 1
    assert "STE003" not in _codes("Use&nbsp;this and &mdash; that.")
    assert "STE003" not in _codes("&#123; &#x1F;")


def test_deed_is_not_a_participle() -> None:
    assert "STE002" not in _codes("It is a deed.")


def test_nothing_flagged_in_inline_code_or_urls() -> None:
    line = "Run `a; b` and `e.g.` then [link](http://x.com/a;b/e.g.) or https://x.com/a;b now."
    assert lint_text(line) == []


def test_contraction_not_possessive() -> None:
    assert _codes("Don't use it.") == ["STE004"]
    assert _codes("The valve's seal.") == []


def test_preferred_word_message() -> None:
    findings = lint_text("We utilize it.")
    assert [f.code for f in findings] == ["STE006"]
    assert "use" in findings[0].message


def test_preferred_phrase_ignores_case_and_whole_word() -> None:
    assert _codes("Prior to that, stop.") == ["STE006"]
    assert _codes("The aviation unit.") == []


def test_semicolon_and_latin_flagged_with_line_number() -> None:
    findings = lint_text("Fine line.\nUse a; b, e.g. this.")
    assert findings == [
        Finding(2, "STE003", "semicolon: write two sentences"),
        Finding(2, "STE005", "latin-abbreviation: replace 'e.g.' with English"),
    ]


def test_nothing_flagged_inside_code() -> None:
    assert lint_text("```\na; b\ne.g.\n```\n") == []


def test_lint_text_never_raises_on_odd_input() -> None:
    for text in ("", "\n\n", "☃\u0000", "```\nonly code", "    indented", "---\n---"):
        assert isinstance(lint_text(text), list)
