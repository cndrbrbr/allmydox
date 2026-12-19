# 5. Building Block View

## 5.1 As-is

| File | Responsibility |
|---|---|
| `main.py` | CLI: `process` (sequential), `stats` |
| `gui.py` | PyQt6 GUI; `_IndexWorker` (QThread) with passes 1–5; model download; settings `~/.allmydox_gui.json`; import log |
| `extractor.py` | text per page for each format |
| `processor.py` | spaCy analysis, codes, pairs, sections for very long texts, `write_analysis`, `process_document` |
| `db.py` | schema, migrations, inserts, `delete_document`, stats |
| `_test_real.py`, `_test_parallel.py` | test scripts (not pytest, not in CI) |

## 5.2 Target (I1)

```mermaid
flowchart TB
    gui["gui.py<br/>_IndexWorker = thin QThread adapter"] --> idx
    cli["main.py process<br/>--jsonl --workers --large-file-mb"] --> idx
    idx["indexer.py (new, Qt-free)<br/>run_index(directory, db, model, …,<br/>on_event, should_stop)"]
    idx --> proc["processor.py"] & ext["extractor.py"] & dbm["db.py"]
```

`indexer.run_index()` contains passes 1–5 moved unchanged from
`_IndexWorker.run()`; Qt signals are replaced by an `on_event(dict)` callback
and `request_stop` by a `should_stop()` callable. `_IndexWorker` maps events
back to its existing signals, so the GUI behaves as before.
