# 3. Context and Scope

```mermaid
flowchart LR
    U((User)) --> GUI["gui.py (PyQt6)"]
    SH((Script / orchestrator)) --> CLI["main.py (CLI)"]
    DOCS[("Documents and export folders<br/>(.pdf .docx .xlsx .txt …)")] --> GUI & CLI
    GUI & CLI --> DB[("allmydox.db")]
    GUI --> LOG[("&lt;db&gt;.import.log")]
    DB --> FTD["findethedox"]
    LO["LibreOffice"] -. ".doc" .- GUI & CLI
    SP["spaCy model"] -.- GUI & CLI
```
