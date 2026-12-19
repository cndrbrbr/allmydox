# 1. Introduction and Goals

> The system-wide view of the document workflow (all four repositories)
> is documented in findethedox: [arc42](https://github.com/cndrbrbr/findethedox/tree/main/doxs/architecture/arc42) and
> [ADRs](https://github.com/cndrbrbr/findethedox/tree/main/doxs/architecture/adr) (added by findethedox PR #4). This folder documents
> only this repository and references the system documentation instead of
> copying it.

## 1.1 Purpose

allmydox indexes documents (PDF, DOC/DOCX, XLS/XLSX, TXT, HTML) into a SQLite
database: nouns, names, verbs and codes with page and position, plus sentence
and paragraph co-occurrence pairs (step ③ of the workflow). The database is the
only interface to findethedox.

| ID | Requirement | Status |
|---|---|---|
| A1 | Index a folder tree; skip unchanged, re-index changed files (mtime) | As-is |
| A2 | Parallel, crash-isolated processing (passes 1–5) | As-is (GUI only) |
| A3 | CLI `process` / `stats` | As-is (sequential, human-readable output) |
| A4 | CLI follows the sub-task contract: `--jsonl`, exit codes, `--version` | **Target (I1)** |
| A5 | CLI uses the same parallel passes as the GUI (`--workers`, `--large-file-mb`) | **Target (I1)** |
| A6 | Remove documents whose files were deleted (`--prune`) | **Target (I3)** |

## 1.2 Quality goals

1. Robustness against crashing / huge files (OOM isolation).
2. Correct, complete index.
3. Throughput on multi-core machines within RAM limits.

## 1.3 Stakeholders

Owner/developer (cndrbrbr); users of the GUI; findethedox (reads the DB);
the findethedox orchestrator (target) as a programmatic caller of the CLI.
