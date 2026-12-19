# Test cases (allmydox)

| ID | Test | File | Checks |
|---|---|---|---|
| TC-DB1 | `test_create_tables*`, `test_migrates_database_without_mtime` | unit/test_db.py | all 14 tables, idempotent, old DB gets `mtime` |
| TC-DB2 | `test_get_or_create_returns_same_id`, `test_document_info` | unit/test_db.py | vocabulary IDs unique; lookup by folder + name |
| TC-DB3 | `test_delete_document_removes_derived_rows` | unit/test_db.py | occurrences and pair rows of one document removed, other document kept |
| TC-EX1 | `test_txt`, `test_empty_txt`, `test_html_skips_script_and_style` | unit/test_extractor.py | text and page numbers; script/style/head ignored |
| TC-EX2 | `test_docx_page_breaks`, `test_xlsx_one_page_per_sheet`, `test_pdf_pages` | unit/test_extractor.py | page = Word page / sheet / PDF page; empty pages left out |
| TC-EX3 | `test_unsupported_extension`, `test_corrupt_pdf_raises` | unit/test_extractor.py | negative cases |
| TC-PR1 | `test_paragraph_spans*`, `test_chunk_spans*`, `test_split_sections*` | unit/test_processor_text.py | paragraphs, 100 000-char chunks, sections keep text and offsets |
| TC-PR2 | `test_code_pattern_matches_whole_token`, `test_is_abbreviation`, `test_code_pairs` | unit/test_processor_text.py | numbers and codes (v1.8) |
| TC-NLP1 | `test_analyze_document_finds_word_kinds`, `test_positions_and_pages` | integration/test_processor.py | nouns as lemmas, names, verbs, codes, pairs; positions point into the text |
| TC-NLP2 | `test_write_analysis`, `test_delete_document_after_real_analysis` | integration/test_processor.py | row counts = analysis; no orphan pair rows |
| TC-NLP3 | `test_analyze_file_in_process`, `test_large_text_is_split_into_sections` | integration/test_processor.py | worker entry point; LargeDocument for long texts |
| TC-NLP4 | `test_parallel_workers`, `test_bad_file_does_not_corrupt_db` | integration/test_processor.py | 2 worker processes; rollback after a failing file |
| TC-CLI1 | `test_process_skip_and_reindex` | e2e/test_cli.py | 4 new → 4 skipped → 1 updated, new fileID (T-A5) |
| TC-CLI2 | `test_no_reindex_changed`, `test_stats`, `test_missing_directory` | e2e/test_cli.py | options, stats output, exit code 1 |
| TC-REG1 | `test_matches_committed_sample_db` | e2e/test_sample_db.py | fresh run = committed sample DB (words, positions, pair counts) |
| TC-REG2 | `test_sample_db_has_expected_content` | e2e/test_sample_db.py | facts the findethedox tests rely on |
