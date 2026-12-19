"""NLP analysis and DB writes with the German model (marked nlp).
Replaces the checks of the former _test_parallel.py."""
import concurrent.futures

import pytest

import db
import processor
from tests.conftest import MODEL, SAMPLE_DOCS, orphans

pytestmark = pytest.mark.nlp

ALPHA = (SAMPLE_DOCS / "projekt_alpha.txt").read_text(encoding="utf-8")


def words(items):
    return {w for w, _, _ in items}


def test_analyze_document_finds_word_kinds():
    a = processor.analyze_document([(1, ALPHA)], MODEL)
    assert a.num_pages == 1
    assert {"projekt", "server", "bericht"} <= words(a.nouns)      # lemmas, lower case
    assert {"Anna", "Schmidt", "Berlin"} <= words(a.names)
    assert {"leiten", "prüfen"} <= words(a.verbs)
    assert {"ERR-0042", "2024-08-23"} <= words(a.codes)
    assert a.noun_sent_pairs and a.noun_para_pairs and a.noun_verb_pairs
    assert a.code_sent_pairs


def test_positions_and_pages():
    a = processor.analyze_document([(1, "Kein Treffer."), (2, ALPHA)], MODEL)
    assert a.num_pages == 2
    for word, page, pos in a.names:
        assert page == 2
        assert ALPHA[pos:pos + len(word)] == word


def test_write_analysis(conn):
    a = processor.analyze_document([(1, ALPHA)], MODEL)
    fid = db.insert_document(conn, "a.txt", "/d", 1, ".txt", 0.0)
    processor.write_analysis(conn, fid, a)
    conn.commit()
    s = db.get_stats(conn)
    assert s["noun_occurrences"] == len(a.nouns)
    assert s["name_occurrences"] == len(a.names)
    assert s["verb_occurrences"] == len(a.verbs)
    assert s["code_occurrences"] == len(a.codes)
    assert s["noun_sentence"] == len(a.noun_sent_pairs)
    assert s["noun_verb_sentence"] == len(a.noun_verb_pairs)
    assert orphans(conn) == {t: 0 for t in orphans(conn)}


def test_delete_document_after_real_analysis(conn):
    for name in ("projekt_alpha.txt", "wartung_server.txt"):
        fid = db.insert_document(conn, name, "/d", 1, ".txt", 0.0)
        processor.process_document(conn, fid, [(1, (SAMPLE_DOCS / name).read_text("utf-8"))], MODEL)
    conn.commit()
    db.delete_document(conn, 1)
    conn.commit()
    for t in ("noun_occurrences", "name_occurrences", "verb_occurrences", "code_occurrences"):
        assert conn.execute(f"SELECT COUNT(*) FROM {t} WHERE fileID=1").fetchone()[0] == 0
    assert orphans(conn) == {t: 0 for t in orphans(conn)}
    assert db.get_stats(conn)["noun_occurrences"] > 0


def test_analyze_file_in_process():
    r = processor._analyze_file(str(SAMPLE_DOCS / "notizen.txt"), MODEL)
    assert isinstance(r, processor.DocumentAnalysis)
    assert "schulung" in words(r.nouns)


def test_large_text_is_split_into_sections(tmp_path, monkeypatch):
    monkeypatch.setattr(processor, "_SECTION_CHARS", 300)
    p = tmp_path / "lang.txt"
    p.write_text("\n\n".join([ALPHA] * 3), encoding="utf-8")
    r = processor._analyze_file(str(p), MODEL)
    assert isinstance(r, processor.LargeDocument)
    assert r.num_chars == len(p.read_text(encoding="utf-8"))
    # sections are cut with the size given here (default bound at import)
    assert len(processor.split_sections([(1, p.read_text("utf-8"))], size=400)) >= 3


def test_parallel_workers(conn):
    """Worker processes analyse, the main process writes (as the GUI does)."""
    paths = sorted(SAMPLE_DOCS.glob("*.txt"))
    with concurrent.futures.ProcessPoolExecutor(max_workers=2) as ex:
        futures = {ex.submit(processor._analyze_file, str(p), MODEL): p for p in paths}
        for f in concurrent.futures.as_completed(futures):
            p = futures[f]
            fid = db.insert_document(conn, p.name, str(p.parent), 1, ".txt", 0.0)
            processor.write_analysis(conn, fid, f.result())
            conn.commit()
    assert db.get_stats(conn)["documents"] == 4
    assert orphans(conn) == {t: 0 for t in orphans(conn)}


def test_bad_file_does_not_corrupt_db(conn, tmp_path):
    good = SAMPLE_DOCS / "notizen.txt"
    bad = tmp_path / "kaputt.pdf"
    bad.write_bytes(b"not a real pdf file at all")
    for p in (good, bad):
        try:
            r = processor._analyze_file(str(p), MODEL)
            fid = db.insert_document(conn, p.name, str(p.parent), 1, p.suffix, 0.0)
            processor.write_analysis(conn, fid, r)
            conn.commit()
        except Exception:
            conn.rollback()
    assert [r[0] for r in conn.execute("SELECT filename FROM documents")] == ["notizen.txt"]
