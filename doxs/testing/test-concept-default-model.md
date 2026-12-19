# Test concept – default model (ADR-A001)

Implemented in `tests/unit/test_default_model.py` (allmydox PR #3, approved
2026-12-19). Uses the pytest layout from the I1 plan / pytest foundation
(`tests/unit/`).

| # | Type | Check | Traces to |
|---|---|---|---|
| T1 | Unit / regression | `main.py` parser without `--model` yields `de_core_news_sm` | T-A3, ADR-A001 |
| T2 | Unit / regression | default of `processor.process_document(model=…)` is `de_core_news_sm` | T-A3, ADR-A001 |
| T3 | Consistency | CLI default equals the default in `setup.sh` and `setup.bat` (read from the scripts) | T-A3 |
| T4 | Consistency | README option table states the same default | T-A3 |
| T5 | Installation (CI, model installed) | `python3 main.py --db <tmp> process <fixture dir>` without `--model` exits without `E050` | T-A3 |

T1–T4 need the spacy package but no model. Deviation from the proposal: T1
does not extract a `build_parser()`; it runs `main.main()` with a patched
`sys.argv` and a stubbed `cmd_process`, so `main.py` changes by one line and
does not collide with the I1 rework. T5 was run manually (see PR #3), not in CI.
