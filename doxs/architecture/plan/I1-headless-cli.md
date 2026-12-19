# I1 – CLI with sub-task contract and shared indexing core (allmydox)

**Status:** Proposal – awaiting developer approval. No code changed.
System plan: findethedox `doxs/architecture/plan/orchestrator-implementation-plan.md`, increment I1.
ADR: findethedox ADR-002 (CLI contract) – *Accepted* (2026-12-19). `--prune` (ADR-005) follows in I3, not here.
Decision: Q5 pytest + GitHub Actions.

## 1. Changes

| # | Change | Files |
|---|---|---|
| 1 | Move passes 1–5 from `_IndexWorker.run()` **unchanged** into `run_index(directory, db_path, model, *, exts, reindex_changed, num_workers, large_file_mb, on_event, should_stop)`; Qt signals → `on_event(dict)`, `request_stop` → `should_stop()`; returns counters | new `indexer.py` |
| 2 | `_IndexWorker` becomes an adapter: calls `run_index`, maps events to the existing `log` / `progress` / `done` signals and log texts | `gui.py` |
| 3 | `main.py process` uses `run_index`; new options `--workers N` (0 = auto, as GUI), `--large-file-mb N` (default 50), `--jsonl`; text output stays the default | `main.py` |
| 4 | Exit codes: 0 no errors, 2 at least one file failed, 1 invalid arguments / DB error | `main.py` |
| 5 | `--version` prints tool version and contract number | `main.py` |
| 6 | `process` accepts several directories (`process DIR [DIR …]`) so documents and export folders go into one run | `main.py`, `indexer.py` |
| 7 | Existing `_test_real.py` / `_test_parallel.py` wrapped as pytest tests (content unchanged); new tests below | `tests/` |
| 8 | README (CLI options), `requirements-dev.txt`, GitHub Actions (Linux + Windows, model `de_core_news_sm` installed in CI, see ADR-A001) | docs, `.github/workflows/tests.yml` |

Default output (human-readable) stays unchanged for compatibility. The
default model changes to `de_core_news_sm` separately (ADR-A001, allmydox PR #3). JSON-lines events (`tool: "allmydox"`):

```text
{"event":"start","tool":"allmydox","version":"1.9.0","contract":1,"total":N}
{"event":"item","path":"…","status":"new|updated|skipped|error","pages":p,"msg":"…"}
{"event":"progress","done":k,"total":N}
{"event":"end","new":a,"updated":b,"skipped":c,"errors":d}
```

## 2. Acceptance criteria

| AC | Criterion |
|---|---|
| AC-A1 | CLI and GUI index the same fixture folder into two empty DBs with identical row counts per table. |
| AC-A2 | A file that kills its worker is retried and does not abort the run; exit code 0 or 2. |
| AC-A3 | `--jsonl` lines validate against the contract schema. |
| AC-A4 | GUI behaviour unchanged (log lines, progress, stop button). |
| AC-A5 | Existing tests `_test_real.py`, `_test_parallel.py` pass. |

## 3. Test concept

| Type | Test |
|---|---|
| Unit | event → text formatting; exit-code mapping; argument parsing (multiple directories) |
| Integration | `run_index` on a fixture folder (TXT, DOCX, PDF generated in the fixture) with 1 and 2 workers → expected row counts; second run all skipped; changed file → updated |
| Integration | large-file threshold set to 0 MB → pass 3 path; very long text → pass 5 path |
| Negative | worker crash simulated (a file type patched to call `os._exit` in the worker) → retried in pass 4, reported as error, exit 2 |
| Contract | `main.py process … --jsonl` as subprocess, schema validation |
| Regression | GUI vs. CLI row-count comparison (AC-A1); existing test scripts as pytest |
| Architecture | `indexer.py` does not import PyQt6 (AST test) |

## 4. Risks and documentation

* Main risk: moving ~350 lines of pass logic (R-A1). Mitigation: pure move first (one commit), adapter second, regression test AC-A1.
* Manuals: `doxs/manuals/` created (installation, CLI, GUI); `usermanual.md` stays and is linked.
