# Test concept – default model (ADR-A001)

Proposal; implemented only after approval of allmydox PR #3. Uses the pytest
layout from the I1 plan / pytest foundation (`tests/unit/`).

| # | Type | Check | Traces to |
|---|---|---|---|
| T1 | Unit / regression | `main.py` parser without `--model` yields `de_core_news_sm` | T-A3, ADR-A001 |
| T2 | Unit / regression | default of `processor.process_document(model=…)` is `de_core_news_sm` | T-A3, ADR-A001 |
| T3 | Consistency | CLI default equals the default in `setup.sh` and `setup.bat` (read from the scripts) | T-A3 |
| T4 | Consistency | README option table states the same default | T-A3 |
| T5 | Installation (CI, model installed) | `python3 main.py --db <tmp> process <fixture dir>` without `--model` exits without `E050` | T-A3 |

T1–T4 need no spaCy model. For T1 the parser is reached via the parser
builder that I1 introduces (or `main.build_parser()` if I1 is not yet merged).
