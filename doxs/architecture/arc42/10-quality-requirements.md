# 10. Quality Requirements

| ID | Scenario | Expected (target) |
|---|---|---|
| Q-A1 | CLI and GUI index the same folder into two empty DBs. | Identical row counts in all tables. |
| Q-A2 | A worker is killed (OOM) during a CLI run. | Crash victims retried (pass 4); exit 0 or 2, never a traceback. |
| Q-A3 | CLI is interrupted and started again. | Already committed documents are skipped. |
| Q-A4 | `--jsonl` output. | Every line parses as JSON and matches the contract schema. |
| Q-A5 | GUI after the refactoring. | Same log texts, progress and result as before (regression). |
