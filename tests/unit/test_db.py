"""db.py: schema, vocabulary tables and deleting a document."""
import sqlite3

import db

TABLES = {
    "documents", "nouns", "noun_occurrences", "names", "name_occurrences",
    "verbs", "verb_occurrences", "noun_sentence", "noun_paragraph",
    "noun_verb_sentence", "codes", "code_occurrences", "code_sentence",
    "code_paragraph",
}


def test_create_tables(conn):
    names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert TABLES <= names
    assert set(db.get_stats(conn)) == TABLES
    assert all(v == 0 for v in db.get_stats(conn).values())


def test_create_tables_is_idempotent(conn):
    db.create_tables(conn)
    db.create_tables(conn)


def test_migrates_database_without_mtime(tmp_path):
    path = str(tmp_path / "old.db")
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE documents (fileID INTEGER PRIMARY KEY, filename TEXT, "
                "folderpath TEXT, size INTEGER, extension TEXT)")
    old.close()
    c = db.connect(path)
    db.create_tables(c)
    cols = [r[1] for r in c.execute("PRAGMA table_info(documents)")]
    assert "mtime" in cols
    c.close()


def test_get_or_create_returns_same_id(conn):
    assert db.get_or_create_noun(conn, "server") == db.get_or_create_noun(conn, "server")
    assert db.get_or_create_noun(conn, "server") != db.get_or_create_noun(conn, "projekt")
    assert db.get_or_create_name(conn, "Anna") == db.get_or_create_name(conn, "Anna")
    assert db.get_or_create_verb(conn, "prüfen") == db.get_or_create_verb(conn, "prüfen")


def test_document_info(conn):
    assert db.get_document_info(conn, "/d", "a.txt") is None
    fid = db.insert_document(conn, "a.txt", "/d", 10, ".txt", 123.5)
    assert db.get_document_info(conn, "/d", "a.txt") == (fid, 123.5)
    assert db.document_exists(conn, "/d", "a.txt")
    assert not db.document_exists(conn, "/other", "a.txt")


def test_delete_document_removes_derived_rows(conn):
    """Two documents share a noun pair; deleting one leaves only the other's rows."""
    noun = db.get_or_create_noun(conn, "server")
    name = db.get_or_create_name(conn, "Anna")
    verb = db.get_or_create_verb(conn, "prüfen")
    keep = {}
    for fname in ("keep.txt", "drop.txt"):
        fid = db.insert_document(conn, fname, "/d", 1, ".txt")
        n = db.insert_noun_occurrence(conn, fid, noun, 1, 0)
        a = db.insert_name_occurrence(conn, fid, name, 1, 5)
        v = db.insert_verb_occurrence(conn, fid, verb, 1, 9)
        db.insert_noun_sentence(conn, "noun", n, "name", a)
        db.insert_noun_paragraph(conn, "noun", n, "name", a)
        db.insert_noun_verb_sentence(conn, "noun", n, v)
        keep[fname] = fid
    db.delete_document(conn, keep["drop.txt"])
    stats = db.get_stats(conn)
    assert stats["documents"] == 1
    for t in ("noun_occurrences", "name_occurrences", "verb_occurrences",
              "noun_sentence", "noun_paragraph", "noun_verb_sentence"):
        assert stats[t] == 1, t
    assert stats["nouns"] == 1          # vocabulary is kept
