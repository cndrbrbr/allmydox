"""main.py as a user runs it: process a folder, run again, change a file."""
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import MODEL

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.nlp


def run(db_path, *args):
    # main.py prints "—"; with a pipe Windows would encode it in the ANSI code
    # page, so ask the child for UTF-8 output
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, str(ROOT / "main.py"), "--db", str(db_path), *args],
                       capture_output=True, text=True, encoding="utf-8", timeout=600, env=env)
    assert r.returncode == 0, r.stderr
    return r.stdout


def process(db_path, docs):
    return run(db_path, "process", str(docs), "--ext", "txt", "--model", MODEL)


def count(db_path, sql):
    c = sqlite3.connect(db_path)
    n = c.execute(sql).fetchone()[0]
    c.close()
    return n


def test_process_skip_and_reindex(tmp_path, docs_dir):
    db_path = tmp_path / "allmydox.db"

    out = process(db_path, docs_dir)
    assert "Found 4 document(s)" in out and "4 new" in out
    assert count(db_path, "SELECT COUNT(*) FROM documents") == 4

    out = process(db_path, docs_dir)
    assert out.count("skipped (unchanged)") == 4 and "No changes." in out

    f = docs_dir / "notizen.txt"
    f.write_text(f.read_text("utf-8") + "\nDie Firma Neumann liefert den Server.\n", "utf-8")
    os.utime(f, (f.stat().st_atime, f.stat().st_mtime + 10))
    out = process(db_path, docs_dir)
    assert "1 updated" in out
    assert count(db_path, "SELECT COUNT(*) FROM documents") == 4
    assert count(db_path, "SELECT COUNT(*) FROM names WHERE name='Neumann'") == 1
    # the changed document gets a new, higher fileID (see arc42 11, T1)
    assert count(db_path, "SELECT fileID FROM documents WHERE filename='notizen.txt'") == 5


def test_no_reindex_changed(tmp_path, docs_dir):
    db_path = tmp_path / "allmydox.db"
    process(db_path, docs_dir)
    f = docs_dir / "notizen.txt"
    os.utime(f, (f.stat().st_atime, f.stat().st_mtime + 10))
    out = run(db_path, "process", str(docs_dir), "--ext", "txt", "--model", MODEL,
              "--no-reindex-changed")
    assert "skipped (already indexed)" in out


def test_stats(tmp_path, docs_dir):
    db_path = tmp_path / "allmydox.db"
    process(db_path, docs_dir)
    out = run(db_path, "stats")
    assert "documents" in out and "code_occurrences" in out


def test_missing_directory(tmp_path):
    r = subprocess.run([sys.executable, str(ROOT / "main.py"), "--db", str(tmp_path / "x.db"),
                        "process", str(tmp_path / "gibtsnicht")],
                       capture_output=True, text=True)
    assert r.returncode == 1
    assert "is not a directory" in r.stderr
