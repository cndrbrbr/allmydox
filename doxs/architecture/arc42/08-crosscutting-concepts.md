# 8. Cross-cutting Concepts

* **Crash isolation:** process pools, `BrokenExecutor` handling, retry pass.
* **Transactions:** one commit per document (resumable after a crash).
* **Change detection:** `(folderpath, filename, mtime)`; a changed file is
  deleted and re-inserted with a new `fileID` (see findethedox ADR-005).
* **Sentences and paragraphs:** paragraph = text between blank lines,
  sentence = spaCy. *Planned (ADR-A002, proposal):* in XLSX/XLS every row
  is a sentence, the sheet stays the paragraph.
* **Target:** sub-task contract (findethedox ADR-002); `--model` is always
  passed by the orchestrator (default model mismatch, see 11).
