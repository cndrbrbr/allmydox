# ADR-A002 – Spreadsheet rows are sentences

**Status:** Proposed (2026-12-19). Implementation approved by the developer
on 2026-12-19 (project thread); implemented in v1.9.0. Set to *Accepted* by
the developer at merge.
**Related:** findethedox plan F1 (sentence panel), same rule on both sides.

## Context

`extractor._extract_xlsx/_extract_xls` return one page per sheet, one line
per row, cells joined with two blanks. A sheet contains no blank line, so
`_paragraph_spans` makes the whole sheet one paragraph, and spaCy decides
the sentences. Cells carry no punctuation, so the German parser joins rows
and also cuts inside rows (verified with `de_core_news_sm` 3.8.0):

```text
'Artikel  Menge  Preis\nServer Wartung  2  450\nLizenz Office  10  120,50\nKunde'
'Müller  Vertrag  2024-08-23\nProjekt Alpha  Status  offen'
```

`noun_sentence`, `noun_verb_sentence` and `code_sentence` therefore link
words of different rows and miss words of the same row. findethedox' sentence
panel shows the whole sheet as one "sentence".

## Decision

For `.xlsx` and `.xls` (new `extractor.is_spreadsheet(path)`):

1. Every row (line) is a sentence of its own.
2. Within a row a sentence ends only after `.` `!` `?` followed by
   whitespace (long cell texts). Regex: `\n\s*|(?<=[.!?])\s+`.
3. The boundaries are set on the tokens before the parser runs
   (`token.is_sent_start = True/False` for every token); the parser keeps
   preset boundaries. Tagger, lemmatizer and NER are unchanged.
4. Paragraph = sheet, as today (`noun_paragraph` / `code_paragraph`
   unchanged; the existing limit of 15 entities per context applies).
5. All other formats are unchanged.

findethedox uses the same rule in its sentence panel (plan F1 there).

## Alternatives

| Alternative | Why not |
|---|---|
| Line break = sentence end for all formats | PDFs and TXT break lines inside sentences; would destroy their sentence pairs. |
| Mark rows in the extracted text (e.g. append `.` to each row) | Changes stored text and character positions; the viewer would show text that is not in the file. |
| Each row its own paragraph too | Loses "same sheet" relations; paragraph pairs are already capped at 15 entities, so large sheets add none anyway. |
| Leave allmydox as is, fix only the viewer | Viewer and two-word search ("in sentence" counts) would disagree. |

## Consequences

* + Sentence pairs of spreadsheets match their rows; viewer and DB agree.
* + No schema change; the DB format stays the same.
* − Already indexed spreadsheets keep the old pairs until they are indexed
  again (delete them from the DB or re-create the DB; `--reindex-changed`
  only catches files whose mtime changed).
* − Signatures gain an optional `rows=False` parameter
  (`analyze_document`, `analyze_section`, `analyze_sections`,
  `process_document`; `LargeDocument.rows`). Default keeps current behaviour.
