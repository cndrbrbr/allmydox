# 6. Runtime View

As-is passes (GUI): 1 scan (skip unchanged / delete changed), 2 parallel pool
for small files, 3 one fresh pool per large file, 4 retry of crash victims,
5 very long texts section by section. Details: README, *Architecture*.

Target (I1), CLI call from the orchestrator:

```mermaid
sequenceDiagram
    participant O as orchestrator
    participant M as main.py
    participant I as indexer.run_index
    O->>M: process DIR --db X --model M --workers 2 --jsonl
    M->>I: run_index(..., on_event=print_json)
    I-->>M: start{total}
    loop passes 1–5
        I-->>M: item{path,status,msg} / progress{done,total}
    end
    I-->>M: end{new,updated,skipped,errors}
    M-->>O: exit 0 (no errors) / 2 (item errors) / 1 (failed)
```
