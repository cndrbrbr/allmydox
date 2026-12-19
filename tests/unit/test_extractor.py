"""extractor.py: text per page for each supported file type."""
from pathlib import Path

import pytest

import extractor


def test_txt(tmp_path):
    p = tmp_path / "a.txt"
    p.write_text("Hallo Welt\n\nZweiter Absatz", encoding="utf-8")
    assert extractor.extract(p) == [(1, "Hallo Welt\n\nZweiter Absatz")]


def test_empty_txt(tmp_path):
    p = tmp_path / "a.txt"
    p.write_text("  \n ", encoding="utf-8")
    assert extractor.extract(p) == []


def test_html_skips_script_and_style(tmp_path):
    p = tmp_path / "a.HTML"
    p.write_text("<html><head><title>T</title><style>x{}</style></head>"
                 "<body><script>var geheim=1;</script><p>Der Server</p>"
                 "<p>läuft</p></body></html>", encoding="utf-8")
    [(page, text)] = extractor.extract(p)
    assert page == 1
    assert "Der Server" in text and "läuft" in text
    assert "geheim" not in text and "x{}" not in text and "T" not in text.split()


def test_docx_page_breaks(tmp_path):
    """Pages follow the page breaks Word records when it lays out and saves
    a document (w:lastRenderedPageBreak)."""
    docx = pytest.importorskip("docx")
    from docx.oxml import OxmlElement
    d = docx.Document()
    d.add_paragraph("Seite eins")
    run = d.add_paragraph().add_run("Seite zwei")
    run._r.insert(0, OxmlElement("w:lastRenderedPageBreak"))
    p = tmp_path / "a.docx"
    d.save(p)
    pages = extractor.extract(p)
    assert [n for n, _ in pages] == [1, 2]
    assert "Seite eins" in pages[0][1] and "Seite zwei" in pages[1][1]


def test_xlsx_one_page_per_sheet(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    wb.active.append(["Nummer", "M393"])
    wb.create_sheet("leer")
    wb.create_sheet("zwei").append(["Server", None, "Berlin"])
    p = tmp_path / "a.xlsx"
    wb.save(p)
    assert extractor.extract(p) == [(1, "Nummer  M393"), (3, "Server  Berlin")]


def test_pdf_pages(tmp_path):
    fitz = pytest.importorskip("fitz")
    doc = fitz.open()
    for text in ("Erste Seite", "", "Dritte Seite"):
        doc.new_page().insert_text((72, 72), text)
    p = tmp_path / "a.pdf"
    doc.save(p)
    pages = extractor.extract(p)
    assert [n for n, _ in pages] == [1, 3]          # empty page left out
    assert "Dritte Seite" in pages[1][1]


def test_unsupported_extension(tmp_path):
    p = tmp_path / "a.xyz"
    p.write_text("x")
    with pytest.raises(ValueError):
        extractor.extract(p)


def test_corrupt_pdf_raises(tmp_path):
    pytest.importorskip("fitz")
    p = tmp_path / "kaputt.pdf"
    p.write_bytes(b"not a real pdf file at all")
    with pytest.raises(Exception):
        extractor.extract(p)
