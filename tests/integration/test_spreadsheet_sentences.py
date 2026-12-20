"""ADR-A002: in spreadsheets every row is a sentence (needs the German model)."""
import pytest
from openpyxl import Workbook

import db
import processor
from tests.conftest import MODEL

pytestmark = pytest.mark.nlp

ROWS = [
    ("Artikel", "Menge", "Preis"),
    ("Server Wartung", 2, 450),
    ("Kunde Müller", "Vertrag", "2024-08-23"),
    ("Projekt Alpha", "Status", "offen"),
]
SHEET = "\n".join("  ".join(str(c) for c in r) for r in ROWS)


def sentences(rows):
    nlp = processor.get_nlp(MODEL)
    doc = processor._row_sentences(nlp, SHEET) if rows else nlp(SHEET)
    return [s.text.strip() for s in doc.sents]


def test_each_row_is_one_sentence():
    assert sentences(rows=True) == ["  ".join(str(c) for c in r) for r in ROWS]


def test_cell_text_with_full_stop_is_split():
    nlp = processor.get_nlp(MODEL)
    doc = processor._row_sentences(nlp, "Notiz  Bitte prüfen. Danach freigeben\nEnde")
    assert [s.text.strip() for s in doc.sents] == ["Notiz  Bitte prüfen.", "Danach freigeben", "Ende"]


def pair_words(analysis):
    """Sentence pairs as sets of the two words (nouns and names)."""
    words = {"noun": [w for w, _, _ in analysis.nouns],
             "name": [w for w, _, _ in analysis.names]}
    return {frozenset((words[t1][i1], words[t2][i2]))
            for i1, t1, i2, t2 in analysis.noun_sent_pairs}


def test_sentence_pairs_stay_within_a_row():
    a = processor.analyze_document([(1, SHEET)], MODEL, rows=True)
    pairs = pair_words(a)
    row_of = {}
    for i, row in enumerate(ROWS):
        for cell in row:
            for w in str(cell).split():
                row_of.setdefault(w.lower(), i)
    for pair in pairs:
        rows = {row_of.get(w.lower()) for w in pair}
        assert len(rows) == 1, pair
    # paragraph pairs are unchanged: the whole sheet is one paragraph
    b = processor.analyze_document([(1, SHEET)], MODEL)
    assert len(a.noun_para_pairs) == len(b.noun_para_pairs)


def test_text_documents_are_unchanged():
    text = "Anna prüft den Server.\nDer Bericht folgt morgen."
    a = processor.analyze_document([(1, text)], MODEL)
    b = processor.analyze_document([(1, text)], MODEL, rows=False)
    assert a.noun_sent_pairs == b.noun_sent_pairs


def test_xlsx_file_end_to_end(tmp_path):
    wb = Workbook()
    for row in ROWS:
        wb.active.append(row)
    path = tmp_path / "liste.xlsx"
    wb.save(path)

    analysis = processor._analyze_file(str(path), MODEL)
    assert pair_words(analysis) == pair_words(
        processor.analyze_document([(1, SHEET)], MODEL, rows=True))

    conn = db.connect(str(tmp_path / "t.db"))
    db.create_tables(conn)
    processor.prime_caches(conn)
    fid = db.insert_document(conn, filename=path.name, folderpath=str(tmp_path),
                             size=path.stat().st_size, extension=".xlsx",
                             mtime=path.stat().st_mtime)
    import extractor
    processor.process_document(conn, fid, extractor.extract(path), MODEL,
                               rows=extractor.is_spreadsheet(path))
    conn.commit()
    n = conn.execute("SELECT COUNT(*) FROM noun_sentence").fetchone()[0]
    assert n == len(analysis.noun_sent_pairs)
    conn.close()


def test_large_spreadsheet_keeps_row_flag(tmp_path, monkeypatch):
    wb = Workbook()
    for row in ROWS * 3:
        wb.active.append(row)
    path = tmp_path / "gross.xlsx"
    wb.save(path)
    monkeypatch.setattr(processor, "_SECTION_CHARS", 50)
    large = processor._analyze_file(str(path), MODEL)
    assert isinstance(large, processor.LargeDocument) and large.rows
    for analysis in processor.analyze_sections(large.sections, MODEL, rows=large.rows):
        assert analysis.noun_sent_pairs is not None
