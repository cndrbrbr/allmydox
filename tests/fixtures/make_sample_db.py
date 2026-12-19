"""Regenerate sample_allmydox.db from the texts in sample_docs/.

    python tests/fixtures/make_sample_db.py [--model de_core_news_sm]

The file is the expected output of allmydox for the sample texts
(tests/e2e/test_sample_db.py) and the test input of findethedox, which keeps
a copy in its own tests/fixtures/.  After a change of the analysis, rebuild
it, review the difference and copy it to findethedox as well.

Folder paths are rewritten to the fixed Windows share SAMPLE_FOLDER and mtimes
to 0, so the file does not depend on where or when it was built.
"""
import argparse
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DOCS = HERE / "sample_docs"
TARGET = HERE / "sample_allmydox.db"
SAMPLE_FOLDER = r"\\fileserver\projekte\sample_docs"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", default="de_core_news_sm")
    args = ap.parse_args()

    if TARGET.exists():
        TARGET.unlink()
    subprocess.run(
        [sys.executable, str(ROOT / "main.py"), "--db", str(TARGET),
         "process", str(DOCS), "--ext", "txt", "--model", args.model],
        check=True,
    )
    conn = sqlite3.connect(TARGET)
    conn.execute("UPDATE documents SET folderpath = ?, mtime = 0", (SAMPLE_FOLDER,))
    conn.commit()
    conn.execute("PRAGMA journal_mode = DELETE")
    conn.execute("VACUUM")
    conn.close()
    for suffix in ("-wal", "-shm"):
        p = Path(str(TARGET) + suffix)
        if p.exists():
            os.remove(p)
    print(f"Wrote {TARGET}")


if __name__ == "__main__":
    main()
