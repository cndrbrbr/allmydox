"""Regression: indexing the sample texts gives exactly the committed
sample_allmydox.db (same words, same counts per document, same pairs).
findethedox tests read the same file, so this test also guards the
contract between the two applications."""
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import MODEL, SAMPLE_DB

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.nlp

VOCAB = {
    "nouns": "SELECT noun FROM nouns",
    "names": "SELECT name FROM names",
    "verbs": "SELECT verb FROM verbs",
    "codes": "SELECT code FROM codes",
}
PER_DOC = {
    kind: f"""SELECT d.filename, w.{col}, o.pagenumber, o.position
              FROM {kind}_occurrences o JOIN {tbl} w USING({kind}ID)
              JOIN documents d USING(fileID)"""
    for kind, tbl, col in [("noun", "nouns", "noun"), ("name", "names", "name"),
                           ("verb", "verbs", "verb"), ("code", "codes", "code")]
}
COUNTS = ["noun_sentence", "noun_paragraph", "noun_verb_sentence",
          "code_sentence", "code_paragraph"]


def snapshot(path) -> dict:
    c = sqlite3.connect(path)
    snap = {k: sorted(r[0] for r in c.execute(sql)) for k, sql in VOCAB.items()}
    snap |= {k: sorted(c.execute(sql).fetchall()) for k, sql in PER_DOC.items()}
    snap |= {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in COUNTS}
    snap["documents"] = sorted(r[0] for r in c.execute("SELECT filename FROM documents"))
    c.close()
    return snap


@pytest.fixture(scope="module")
def fresh_db(tmp_path_factory):
    import shutil
    from tests.conftest import SAMPLE_DOCS
    tmp = tmp_path_factory.mktemp("sample")
    docs = tmp / "sample_docs"
    shutil.copytree(SAMPLE_DOCS, docs)
    db_path = tmp / "allmydox.db"
    subprocess.run([sys.executable, str(ROOT / "main.py"), "--db", str(db_path),
                    "process", str(docs), "--ext", "txt", "--model", MODEL],
                   check=True, capture_output=True)
    return db_path


def test_matches_committed_sample_db(fresh_db):
    expected, got = snapshot(SAMPLE_DB), snapshot(fresh_db)
    for key in expected:
        assert got[key] == expected[key], (
            f"{key} differs from tests/fixtures/sample_allmydox.db; if the change "
            f"is intended, run tests/fixtures/make_sample_db.py")


def test_sample_db_has_expected_content():
    """Pins the facts the findethedox tests rely on."""
    s = snapshot(SAMPLE_DB)
    assert s["documents"] == ["notizen.txt", "projekt_alpha.txt",
                              "vertrag_kunde.txt", "wartung_server.txt"]
    assert {"server", "projekt", "fehler", "vertrag"} <= set(s["nouns"])
    assert {"Anna", "Schmidt", "Peter", "Wagner", "Berlin", "Hamburg"} <= set(s["names"])
    assert set(s["codes"]) == {"0600997", "2024-08-23", "ERR-0042", "M393"}
    assert sum(1 for _, w, *_ in s["noun"] if w == "server") == 5
