# T0 – Test foundation: pytest, sample database, CI (allmydox)

**Status:** Approved for implementation by the developer on 2026-12-19 (PR #4, comment on a8387ce); implemented on the same branch.
Belongs to: I1 change 7 + 8 ([I1-headless-cli.md](I1-headless-cli.md)), done first as its own step
so that I1 and later increments start from a green test suite.
Companion proposal in findethedox (same sample database): `doxs/architecture/plan/T0-test-foundation.md` there.
Decision basis: Q5 pytest + GitHub Actions (accepted 2026-12-19). Addresses T-A6 (arc42 chapter 11).

## A. Goal and acceptance criteria

| AC | Criterion |
|---|---|
| AC-T1 | `python -m pytest` runs all automated tests of allmydox from the repository root; no test needs production data, network or a GUI. |
| AC-T2 | Tests that need the spaCy model are marked `nlp` and are reported as *skipped* (never passed) when the model is missing. |
| AC-T3 | A small, versioned sample database `tests/fixtures/sample_allmydox.db` is the expected output of allmydox for four committed sample texts; a test re-indexes the texts and fails on any difference. |
| AC-T4 | The same file is the test input of findethedox (contract between the two applications). |
| AC-T5 | GitHub Actions runs the suite on Linux and Windows for every pull request and push to `main`. |
| AC-T6 | The checks of `_test_parallel.py` are all covered by pytest tests; the script is removed. `_test_real.py` stays as a manual tool (it needs a real document folder). |

## B. Starting point

* `_test_parallel.py`: script with its own PASS/FAIL printing, English texts, `en_core_web_sm`, not run in CI.
* `_test_real.py`: manual run against a real folder given on the command line.
* No `tests/` folder, no `requirements-dev.txt`, no CI.

## C. Target

```mermaid
flowchart LR
    T[tests/fixtures/sample_docs/*.txt] -->|main.py process<br/>de_core_news_sm 3.8.0| DB[(tests/fixtures/<br/>sample_allmydox.db)]
    DB -->|e2e/test_sample_db.py<br/>compares fresh run| A[allmydox CI]
    DB -->|copy in tests/fixtures| F[findethedox tests<br/>query + cache]
```

The sample texts are German (the production model of the setup scripts is
`de_core_news_sm`) and contain the four kinds allmydox stores: nouns
(*Server, Projekt, Vertrag*), names (*Anna Schmidt, Peter Wagner, Berlin,
Hamburg*), verbs and codes (*ERR-0042, M393, 0600997, 2024-08-23*).
`tests/fixtures/make_sample_db.py` regenerates the database; stored folder
paths are set to `\\fileserver\projekte\sample_docs` and mtimes to 0, so the
file is byte-identical on every rebuild (verified).

## D. Architecture decisions

* No new ADR: test tooling only, no change to components or interfaces.
* Consistent with ADR-002 (CLI tests run `main.py` as a sub-process) and Q5.
* **Deviation from the approved I1 text:** I1 change 7 said "content unchanged"
  and change 8 installs `en_core_web_sm` in CI. This proposal rewrites the
  `_test_parallel.py` checks as pytest tests on the German sample texts and
  installs `de_core_news_sm` 3.8.0 in CI. Reason: one model and one set of
  test texts for allmydox and findethedox; the pinned model version keeps the
  sample database reproducible.

## E. Implementation plan (files)

| File | Change |
|---|---|
| `pytest.ini` | test path, `pythonpath = .`, marker `nlp` |
| `requirements-dev.txt` | `-r requirements.txt`, `pytest>=8.0` |
| `.gitignore` | keep `*.db` ignored, except `tests/fixtures/*.db` |
| `tests/conftest.py` | fixtures (empty DB, copy of sample texts), skip of `nlp` tests without model, orphan-row check |
| `tests/fixtures/sample_docs/*.txt`, `sample_allmydox.db`, `make_sample_db.py` | sample data (~170 KB DB) |
| `tests/unit/test_db.py`, `test_extractor.py`, `test_processor_text.py` | unit tests without model |
| `tests/integration/test_processor.py` | NLP analysis, DB writes, worker processes, bad file (replaces `_test_parallel.py`) |
| `tests/e2e/test_cli.py`, `test_sample_db.py` | CLI runs and sample-database regression |
| `.github/workflows/tests.yml` | Linux + Windows, Python 3.12, model wheel from GitHub releases |
| `_test_parallel.py` | removed (all checks moved) |

No change to `db.py`, `extractor.py`, `processor.py`, `main.py`, `gui.py`.

## F. Test concept

See [../../testing/test-strategy.md](../../testing/test-strategy.md),
[test-cases.md](../../testing/test-cases.md) and
[traceability.md](../../testing/traceability.md).
Prototype run in a Linux container (Python 3.13, spaCy 3.8, de_core_news_sm 3.8.0):
50 tests, 50 passed, 0 failed, 0 skipped, about 9 s. Windows not yet run (CI will).

## G. Risks and documentation

* A new spaCy or model version can change lemmas → `test_sample_db.py` fails.
  Intended: the failure shows the change; the model is pinned in CI and the
  file is rebuilt with `make_sample_db.py` on purpose.
* Findings made while writing the tests (not changed here, for later
  increments): `.docx` pages follow only Word's *rendered* page breaks
  (`w:lastRenderedPageBreak`); documents saved by other tools come out as one
  page. `split_sections()` binds its default size at import time.
* Manuals: administrator manual gets a short "Running the tests" section once
  `doxs/manuals/` exists (I1); README gets the test command.

## H. Approval status

```text
STATUS: IMPLEMENTED – AWAITING FINAL REVIEW
Architecture analysis: Completed
arc42 documentation: Prepared (chapter 11 T-A6, doxs/testing/)
ADR compliance: Checked (no new ADR; deviation from I1 change 7/8 named in D)
Implementation proposal: Completed
Test concept: Prepared
Implementation authorized: YES (PR #4, 2026-12-19)
```
