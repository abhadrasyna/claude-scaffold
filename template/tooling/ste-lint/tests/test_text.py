from ste_lint.text import Line, extract_prose, split_sentences


def test_extract_prose_skips_fence() -> None:
    text = "a\n```\nx\n```\nb\n"
    assert [line.number for line in extract_prose(text)] == [1, 5]


def test_extract_prose_blanks_inline_code_and_url() -> None:
    lines = extract_prose("Run `a;b` at https://x.io/a;b now.")
    assert len(lines) == 1
    assert ";" not in lines[0].text
    assert len(lines[0].text) == len("Run `a;b` at https://x.io/a;b now.")


def test_extract_prose_skips_front_matter_and_tables() -> None:
    text = "---\ntitle: x; y\n---\n| a | b |\nProse line.\n"
    assert extract_prose(text) == [Line(5, "Prose line.")]


def test_split_sentences_keeps_decimal_and_abbreviation() -> None:
    sentences = split_sentences(extract_prose("Use 0.24 in. Stop."))
    assert [s.text for s in sentences] == ["Use 0.24 in.", "Stop."]
    assert split_sentences(extract_prose("Use it, e.g. now. Done."))[0].text == "Use it, e.g. now."


def test_split_sentences_heading_is_own_sentence() -> None:
    sentences = split_sentences(extract_prose("# Setup\nRun the tool now."))
    assert [s.number for s in sentences] == [1, 2]
    assert [s.text for s in sentences] == ["Setup", "Run the tool now."]


def test_extract_prose_empty_text() -> None:
    assert extract_prose("") == []
    assert split_sentences([]) == []


def test_comments_and_list_items() -> None:
    text = "<!-- a\nb -->\n- One.\n- Two\n    code\n"
    sentences = split_sentences(extract_prose(text))
    assert [(s.number, s.text) for s in sentences] == [(3, "One."), (4, "Two code")]
