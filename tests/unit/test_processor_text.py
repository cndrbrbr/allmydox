"""processor.py helpers that do not need a spaCy model: paragraphs,
chunks, sections, code patterns."""
import pytest

import processor


def test_paragraph_spans():
    text = "Absatz eins.\nNoch eins.\n\nAbsatz zwei.\n \n\nDrei."
    parts = [text[s:e] for s, e in processor._paragraph_spans(text)]
    # whitespace-only pieces may appear; analyze_section skips them
    assert [p for p in parts if p.strip()] == ["Absatz eins.\nNoch eins.", "Absatz zwei.", "Drei."]


def test_paragraph_spans_without_text():
    assert processor._paragraph_spans("") == [(0, 0)]


def test_chunk_spans_split_at_line_break():
    text = "a" * 6 + "\n" + "b" * 6
    spans = processor._chunk_spans(text, [(0, len(text))], limit=10)
    assert [text[s:e] for s, e in spans] == ["a" * 6, "b" * 6]


def test_chunk_spans_hard_cut_without_whitespace():
    text = "x" * 25
    spans = processor._chunk_spans(text, [(0, 25)], limit=10)
    assert [e - s for s, e in spans] == [10, 10, 5]


def test_split_sections_keeps_all_text_and_offsets():
    pages = [(1, "A" * 30 + "\n\n" + "B" * 30), (2, "C" * 10)]
    sections = processor.split_sections(pages, size=40)
    assert len(sections) > 1
    assert all(sum(len(t) for _, t, _ in s) <= 40 for s in sections)
    for page_num, text, offset in (part for s in sections for part in s):
        page_text = dict(pages)[page_num]
        assert page_text[offset:offset + len(text)] == text


def test_split_sections_small_document_is_one_section():
    pages = [(1, "kurz"), (2, "auch kurz")]
    assert processor.split_sections(pages) == [[(1, "kurz", 0), (2, "auch kurz", 0)]]


@pytest.mark.parametrize("token", [
    "0600997", "M393", "ERR-0042", "2024-08-23", "10:15:02", "192.168.0.1",
    "1.234,56", "v2.3.1",
])
def test_code_pattern_matches_whole_token(token):
    assert processor._CODE_RE.fullmatch(token)


@pytest.mark.parametrize("text, expected", [
    ("ERR", True), ("HTTP", True), ("OK", True),
    ("A", False), ("Err", False), ("ABCDEFGHIJK", False), ("M3", False),
])
def test_is_abbreviation(text, expected):
    assert processor._is_abbreviation(text) is expected


def test_code_pairs():
    pairs = list(processor._code_pairs([0, 1], [(5, "noun")]))
    assert pairs == [(0, 5, "noun"), (0, 1, "code"), (1, 5, "noun")]
