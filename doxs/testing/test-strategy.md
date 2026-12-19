# Test strategy (allmydox)

| Item | Rule |
|---|---|
| Framework | pytest (Q5), configuration in `pytest.ini`, run with `python -m pytest` from the repository root |
| CI | GitHub Actions, `ubuntu-latest` + `windows-latest`, Python 3.12 |
| Test data | only `tests/fixtures/`: four German sample texts and `sample_allmydox.db` (expected output); files created in `tmp_path`; never production data |
| Model | `de_core_news_sm` 3.8.0; tests that need it carry the marker `nlp` and are *skipped* without it |
| Isolation | every test uses its own temporary database; the committed sample DB is only read |
| Manual tools | `_test_real.py` (indexes a real folder into a temporary DB) is not part of the suite |

## Test levels

| Level | Folder | Needs model | Content |
|---|---|---|---|
| Unit | `tests/unit/` | no | schema and vocabulary (`db.py`), text extraction per file type (`extractor.py`), paragraph / chunk / section splitting and code patterns (`processor.py`) |
| Integration | `tests/integration/` | yes | `analyze_document` → `write_analysis` → DB; worker processes; corrupt file; `delete_document` leaves no orphan rows |
| End-to-end | `tests/e2e/` | yes | `main.py process` / `stats` as sub-process; skip unchanged, re-index changed; regression against `sample_allmydox.db` |

## Updating the sample database

1. Change texts in `tests/fixtures/sample_docs/` or the analysis code.
2. `python tests/fixtures/make_sample_db.py`
3. Review the difference (`test_sample_db.py` names the table), commit, copy the
   file to findethedox `tests/fixtures/` and run its tests.
