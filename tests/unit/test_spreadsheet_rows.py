"""ADR-A002: spreadsheet rows are sentences – helpers without a spaCy model."""
from pathlib import Path

import pytest

import extractor
import processor


@pytest.mark.parametrize("name, expected", [
    ("a.xlsx", True), ("B.XLS", True), ("a.csv", False), ("a.txt", False), ("a.docx", False),
])
def test_is_spreadsheet(name, expected):
    assert extractor.is_spreadsheet(Path(name)) is expected


def test_row_sentence_starts():
    """Boundaries: after every line break, and after . ! ? plus whitespace."""
    text = "Kunde  Müller\nServer  2.5  ok. Danach  neu\nEnde"
    starts = sorted(m.end() for m in processor._ROW_SENT_RE.finditer(text))
    pieces = [text[a:b].strip() for a, b in zip([0] + starts, starts + [len(text)])]
    assert pieces == ["Kunde  Müller", "Server  2.5  ok.", "Danach  neu", "Ende"]
