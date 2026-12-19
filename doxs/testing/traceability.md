# Traceability (allmydox)

| Requirement / feature | Source | Building block | Tests |
|---|---|---|---|
| Index PDF, DOCX, XLSX, TXT, HTML page by page | README, arc42 ch. 1 | `extractor.py` | TC-EX1, TC-EX2, TC-EX3 |
| Nouns, names, verbs with sentence / paragraph pairs | README, arc42 ch. 5 | `processor.py`, `db.py` | TC-NLP1, TC-NLP2, TC-DB1 |
| Numbers and codes (v1.8) | CHANGES.md | `processor.py` | TC-PR2, TC-NLP1, TC-REG1 |
| Very long texts in sections (v1.8.1) | CHANGES.md | `processor.py` | TC-PR1, TC-NLP3 |
| Parallel workers, crash isolation | arc42 ch. 6, Q-A2 | `processor._analyze_file`, `gui.py` passes | TC-NLP4 |
| Skip unchanged, re-index changed files | README, Q-A3 | `main.py`, `db.py` | TC-CLI1, TC-CLI2, TC-DB3 |
| DB contract with findethedox | ADR-002 (system), arc42 ch. 3 | `db.create_tables` schema | TC-REG1, TC-REG2, findethedox tests |
| Spreadsheet row = sentence (v1.9.0) | ADR-A002, plan F1 | `extractor.is_spreadsheet`, `processor._row_sentences` | TC-XLS1, TC-XLS2, TC-XLS3, TC-REG1 |
