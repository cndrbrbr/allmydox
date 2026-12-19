# 11. Risks and Technical Debt

| ID | Finding (verified in code) | Addressed in |
|---|---|---|
| T-A1 | Pass logic exists only inside the Qt `_IndexWorker`; the CLI is sequential without crash isolation. | I1 |
| T-A2 | CLI output is human-readable only; exit code is 0 even when files failed. | I1 |
| T-A3 | CLI default model `en_core_web_sm`, setup installs `de_core_news_sm`. | Fixed in v1.8.2: default `de_core_news_sm` (`processor.DEFAULT_MODEL`, ADR-A001, PR #3) |
| T-A4 | Deleted files stay in the DB. | I3 (`--prune`) |
| T-A5 | Re-index gives a new `fileID` → findethedox caches become stale. | I3 (findethedox ADR-005) |
| T-A6 | Tests are scripts, not run in CI. | T0 (proposal: pytest suite, sample DB, CI – `plan/T0-test-foundation.md`), then I1 |
| T-A7 | Spreadsheets: a sheet is one paragraph and spaCy decides sentences across rows (cells have no punctuation) → sentence pairs link words of different rows. | Fixed in v1.9.0 (F1 / ADR-A002) |
| R-A1 | Moving ~350 lines of pass logic can change GUI behaviour. | Pure move + adapter; regression test Q-A1/Q-A5 |
