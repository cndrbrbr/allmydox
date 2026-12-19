# ADR-A001 – Default spaCy model `de_core_news_sm` for the CLI

**Status:** Proposed (2026-12-19). Direction chosen by the developer on
2026-12-19 (project thread); implementation approved on allmydox PR #3
(`APPROVED FOR IMPLEMENTATION`, 2026-12-19) and implemented there in v1.8.2.
Set to *Accepted* by the developer at merge.
**Supersedes:** the "default unchanged (compatibility)" handling of risk T-A3
in the I1 plan.

## Context

`setup.sh` / `setup.bat` install only `de_core_news_sm` by default. The CLI
(`main.py process --model`) and `processor.process_document(model=…)` default
to `en_core_web_sm`. After a standard setup, `python3 main.py process <dir>`
without `--model` fails for every file with
`[E050] Can't find model 'en_core_web_sm'`. The GUI is not affected (the model
is chosen in the UI). User manual, GUI model list and `_test_real.py` are
German-first. The orchestrator (findethedox ADR-002) passes `--model`
explicitly and is not affected either way.

## Decision

The default of `--model` and of `process_document(model=…)` becomes
`de_core_news_sm`, the same as the setup default. It is defined once as
`processor.DEFAULT_MODEL`; `main.py` uses that constant.

## Alternatives

1. **Keep `en_core_web_sm`, orchestrator passes `--model`** (previous I1
   handling). Rejected: direct CLI use after standard setup stays broken.
2. **Setup installs `en_core_web_sm`.** Rejected: changes the documented,
   German default language.
3. **Setup installs both models.** Rejected: double download; CLI would still
   analyse in English by default.
4. **`--model` mandatory.** Rejected: breaks existing calls.

## Rationale

Smallest change that makes setup, CLI and documentation agree.

## Consequences

- Users who ran the CLI without `--model` on English texts with
  `en_core_web_sm` installed must now pass `--model en_core_web_sm`.
  Noted in CHANGES.md.
- Existing databases are unaffected.
- CI installs `de_core_news_sm` (as the pytest foundation in allmydox PR #4
  already does).
