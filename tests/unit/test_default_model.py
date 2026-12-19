"""Default spaCy model: CLI and setup must agree (ADR-A001, risk T-A3).

Regression for: `main.py process` defaulted to en_core_web_sm while setup
installs de_core_news_sm, so every file failed after a standard setup.
Test concept: doxs/testing/test-concept-default-model.md (T1-T4).
No spaCy model is needed; the spacy package is.
"""
from __future__ import annotations

import inspect
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import main  # noqa: E402
import processor  # noqa: E402

EXPECTED = "de_core_news_sm"


def _cli_args(monkeypatch, argv):
    """Run main.main() with argv and capture the parsed process args."""
    seen = {}
    monkeypatch.setattr(main, "cmd_process", lambda args: seen.setdefault("args", args))
    monkeypatch.setattr(sys, "argv", ["main.py", *argv])
    main.main()
    return seen["args"]


# T1
def test_cli_default_model(monkeypatch, tmp_path):
    args = _cli_args(monkeypatch, ["process", str(tmp_path)])
    assert args.model == EXPECTED


def test_cli_explicit_model_still_wins(monkeypatch, tmp_path):
    args = _cli_args(monkeypatch, ["process", str(tmp_path), "--model", "en_core_web_sm"])
    assert args.model == "en_core_web_sm"


# T2
def test_process_document_default_model():
    default = inspect.signature(processor.process_document).parameters["model"].default
    assert default == EXPECTED == processor.DEFAULT_MODEL


# T3
@pytest.mark.parametrize("script, pattern", [
    ("setup.sh", r'SPACY_MODEL="\$\{1:-([a-z_]+)\}"'),
    ("setup.bat", r"set SPACY_MODEL=([a-z_]+)"),
])
def test_setup_installs_cli_default(script, pattern):
    text = (ROOT / script).read_text(encoding="utf-8")
    m = re.search(pattern, text)
    assert m, f"default model not found in {script}"
    assert m.group(1) == processor.DEFAULT_MODEL


# T4
def test_readme_documents_default():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    row = next(l for l in readme.splitlines() if l.startswith("| `--model MODEL`"))
    assert f"`{processor.DEFAULT_MODEL}`" in row
