# 4. Solution Strategy

* **As-is:** extraction per format (`extractor.py`) → spaCy analysis into a
  serialisable `DocumentAnalysis` (`processor.py`) → written by the main
  process (`db.py`). The GUI runs five passes with process pools for crash
  isolation; the CLI runs one file after another in-process.
* **Target (I1):** move the pass logic out of the Qt worker into a Qt-free
  module used by both GUI and CLI, so that the CLI gets the same robustness and
  throughput, and give the CLI the common sub-task contract
  (findethedox ADR-002).
