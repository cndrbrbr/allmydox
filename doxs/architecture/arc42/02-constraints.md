# 2. Constraints

| ID | Constraint |
|---|---|
| C1 | Python 3.9+; spaCy ≥ 3.7 and a model per language; PyQt6 for the GUI. |
| C2 | Each worker process loads its own spaCy model (≈100–800 MB). |
| C3 | `.doc` needs LibreOffice. |
| C4 | SQLite, WAL mode; all writes from the main process. |
| C5 | The DB schema is a contract with findethedox (must stay compatible). |
| C6 | Development rules: `AGENTS.md`. |
