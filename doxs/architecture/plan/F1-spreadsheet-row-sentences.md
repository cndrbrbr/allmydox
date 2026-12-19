# F1 – Spreadsheet rows as sentences (allmydox)

**Status:** Approved by the developer (2026-12-19, project thread) – implemented in v1.9.0.
ADR: [ADR-A002](../adr/ADR-A002-spreadsheet-row-sentences.md) (*Proposed*).
Counterpart: findethedox plan `F1-F2-excel-sentences-cache-update.md` (viewer).

## 1. Changes

| # | Change | Files |
|---|---|---|
| 1 | `SPREADSHEET_EXTENSIONS = (".xlsx", ".xls")`, `is_spreadsheet(path)` | `extractor.py` |
| 2 | `_ROW_SENT_RE`, `_row_sentences(nlp, text)`: `make_doc`, set `is_sent_start` for every token from the regex, then run the pipeline components | `processor.py` |
| 3 | Optional `rows: bool = False` on `analyze_document`, `analyze_section`, `_analyze_section`, `analyze_sections`, `process_document`; `LargeDocument.rows`; `_analyze_file` sets it from the extension | `processor.py` |
| 4 | Call sites pass the flag: CLI `process_document(..., rows=extractor.is_spreadsheet(path))`, GUI `analyze_sections(..., rows=large.rows)` (small files go through `_analyze_file` already). If I1 moves the passes to `indexer.py` first, the same two lines move there | `main.py`, `gui.py` |
| 5 | CHANGES.md / version v1.9.x; user manual: note that spreadsheets are read row by row and that existing spreadsheets must be indexed again | docs |

No schema change, no new dependency.

## 2. Acceptance criteria

| AC | Criterion |
|---|---|
| AC-X1 | In an XLSX/XLS every row is one sentence; no `noun_sentence` pair links words of two rows. |
| AC-X2 | A cell text with `. ` / `! ` / `? ` is split there as well. |
| AC-X3 | TXT, PDF, DOCX, DOC, HTML: analysis results unchanged (sample DB stays byte-identical, existing tests green). |
| AC-X4 | Large spreadsheets (> `_SECTION_CHARS`, analysed in sections) keep the row rule. |

## 3. Test concept

| Type | Test | AC |
|---|---|---|
| Unit | `is_spreadsheet` per extension; boundary regex on a sample sheet text | X1, X2 |
| Integration (nlp) | `_row_sentences` on a sheet: one sentence per row; cell with full stop split; sentence pairs stay within a row; paragraph pairs unchanged | X1, X2 |
| Integration (nlp) | XLSX written with openpyxl → `_analyze_file` and `process_document` give the row pairs | X1 |
| Integration (nlp) | `_SECTION_CHARS` lowered → `LargeDocument.rows` is set and passed to `analyze_sections` | X4 |
| Regression | existing suite incl. `tests/e2e/test_sample_db.py` (byte-identical sample DB) | X3 |

A prepared implementation (code + tests, 68 passed locally with
`de_core_news_sm` 3.8.0) is kept outside the repository until approval.

## 4. Risks

* Already indexed spreadsheets keep the old pairs until re-indexed (documented in the manual).
* If a future spaCy version ignored preset boundaries, AC-X1 tests would fail in CI.
