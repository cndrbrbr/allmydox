"""Shared fixtures.

tests/fixtures/sample_docs/       four short German texts (test input)
tests/fixtures/sample_allmydox.db what allmydox makes of them with
                                  de_core_news_sm 3.8.0 (expected output,
                                  regenerate with make_sample_db.py)
"""
import shutil
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE_DOCS = FIXTURES / "sample_docs"
SAMPLE_DB = FIXTURES / "sample_allmydox.db"
MODEL = "de_core_news_sm"


def _model_installed() -> bool:
    try:
        import spacy
        return spacy.util.is_package(MODEL)
    except Exception:
        return False


requires_model = pytest.mark.skipif(not _model_installed(),
                                    reason=f"spaCy model {MODEL} not installed")


def pytest_collection_modifyitems(items):
    for item in items:
        if item.get_closest_marker("nlp"):
            item.add_marker(requires_model)


@pytest.fixture
def docs_dir(tmp_path) -> Path:
    """A private copy of the sample documents."""
    dst = tmp_path / "docs"
    shutil.copytree(SAMPLE_DOCS, dst)
    return dst


@pytest.fixture
def conn(tmp_path):
    """Empty allmydox database with the current schema."""
    import db
    import processor
    c = db.connect(str(tmp_path / "test.db"))
    db.create_tables(c)
    processor.prime_caches(c)
    yield c
    c.close()


ORPHAN_CHECKS = {
    "noun_sentence": """
        SELECT COUNT(*) FROM noun_sentence s WHERE
           (s.occ1_type='noun' AND s.occ1_id NOT IN (SELECT nounOccurrenceID FROM noun_occurrences))
        OR (s.occ1_type='name' AND s.occ1_id NOT IN (SELECT nameOccurrenceID FROM name_occurrences))
        OR (s.occ2_type='noun' AND s.occ2_id NOT IN (SELECT nounOccurrenceID FROM noun_occurrences))
        OR (s.occ2_type='name' AND s.occ2_id NOT IN (SELECT nameOccurrenceID FROM name_occurrences))""",
    "noun_verb_sentence": """
        SELECT COUNT(*) FROM noun_verb_sentence s WHERE
           s.verb_occ_id NOT IN (SELECT verbOccurrenceID FROM verb_occurrences)
        OR (s.noun_occ_type='noun' AND s.noun_occ_id NOT IN (SELECT nounOccurrenceID FROM noun_occurrences))
        OR (s.noun_occ_type='name' AND s.noun_occ_id NOT IN (SELECT nameOccurrenceID FROM name_occurrences))""",
    "code_sentence": """
        SELECT COUNT(*) FROM code_sentence s WHERE
           s.code_occ_id NOT IN (SELECT codeOccurrenceID FROM code_occurrences)""",
}


def orphans(c) -> dict[str, int]:
    """Pair rows that point to a missing occurrence, per table."""
    return {t: c.execute(sql).fetchone()[0] for t, sql in ORPHAN_CHECKS.items()}
