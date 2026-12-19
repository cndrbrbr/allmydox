"""GUI front-end for allmydox — select a folder and a database, then index."""
from __future__ import annotations

import concurrent.futures
import datetime
import time
import json
import os
import platform
import subprocess
import sys
import traceback
from pathlib import Path

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QFileDialog, QPlainTextEdit,
    QComboBox, QProgressBar, QListWidget, QListWidgetItem, QSizePolicy,
    QFrame, QCheckBox, QButtonGroup, QRadioButton, QSpinBox,
)
from PyQt6.QtGui import QTextCursor, QColor

import db
import extractor
import processor


# ---------------------------------------------------------------------------
# Import log helpers
# ---------------------------------------------------------------------------

def _log_path(db_path: str) -> Path:
    """Return the import log file path next to the database."""
    p = Path(db_path)
    return p.with_name(p.stem + ".import.log")


def _open_file(path: Path):
    """Open a file with the system default application."""
    try:
        if platform.system() == "Windows":
            os.startfile(str(path))
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Known spaCy models available for download
# ---------------------------------------------------------------------------

SPACY_VERSION = "3.8.0"

KNOWN_MODELS: dict[str, str] = {
    "de_core_news_sm": "German (small)",
    "de_core_news_md": "German (medium)",
    "de_core_news_lg": "German (large)",
    "en_core_web_sm":  "English (small)",
    "en_core_web_md":  "English (medium)",
    "en_core_web_lg":  "English (large)",
    "fr_core_news_sm": "French (small)",
    "fr_core_news_md": "French (medium)",
    "es_core_news_sm": "Spanish (small)",
    "it_core_news_sm": "Italian (small)",
    "nl_core_news_sm": "Dutch (small)",
    "pt_core_news_sm": "Portuguese (small)",
    "pl_core_news_sm": "Polish (small)",
}

DEFAULT_MODELS_DIR = Path.home() / ".allmydox_models"
SETTINGS_FILE      = Path.home() / ".allmydox_gui.json"


# ---------------------------------------------------------------------------
# Helpers — model discovery
# ---------------------------------------------------------------------------

def _folder_models(folder: Path) -> list[str]:
    """Return model names found as packages in a models folder."""
    if not folder.exists():
        return []
    result = []
    for d in sorted(folder.iterdir()):
        if d.is_dir() and (d / "meta.json").exists():
            result.append(d.name)   # directory name IS the package name (e.g. de_core_news_lg)
    return result


def _model_data_path(models_folder: Path, model_name: str) -> str | None:
    """Return the spaCy model data directory path for a folder-installed model.

    pip --target installs de_core_news_lg as:
      <folder>/de_core_news_lg/de_core_news_lg-3.8.0/   <- model data here
    spacy.load() accepts this path directly, which is more robust than
    sys.path manipulation.
    """
    pkg_dir = models_folder / model_name
    if not pkg_dir.is_dir():
        return None
    for sub in sorted(pkg_dir.iterdir()):
        if sub.is_dir() and (sub / "config.cfg").exists():
            return str(sub)
    return None


def _system_models() -> list[str]:
    """Return spaCy models already installed in the Python environment."""
    try:
        import spacy.util
        return sorted(spacy.util.get_installed_models())
    except Exception:
        return []


# ---------------------------------------------------------------------------
# Background workers
# ---------------------------------------------------------------------------

class _DownloadWorker(QThread):
    log  = pyqtSignal(str)
    done = pyqtSignal(bool, str)   # success, message

    def __init__(self, model: str, target_dir: Path):
        super().__init__()
        self._model  = model
        self._target = target_dir

    def run(self):
        try:
            self._target.mkdir(parents=True, exist_ok=True)
            url = (
                f"https://github.com/explosion/spacy-models/releases/download/"
                f"{self._model}-{SPACY_VERSION}/"
                f"{self._model}-{SPACY_VERSION}-py3-none-any.whl"
            )
            self.log.emit(f"Downloading {self._model} {SPACY_VERSION} …")
            result = subprocess.run(
                [sys.executable, "-m", "pip", "install",
                 "--target", str(self._target), "--quiet", url],
                capture_output=True, text=True,
            )
            if result.returncode == 0:
                self.done.emit(True, f"{self._model} installed successfully.")
            else:
                self.done.emit(False, (result.stderr or result.stdout).strip())
        except Exception:
            self.done.emit(False, traceback.format_exc())


class _IndexWorker(QThread):
    log      = pyqtSignal(str)
    progress = pyqtSignal(int, int)
    done     = pyqtSignal(bool, str)

    def __init__(self, directory: str, db_path: str, model: str,
                 models_folder: str, exts: list[str], reindex_changed: bool,
                 log_path: str, num_workers: int = 0, large_file_mb: int = 50):
        super().__init__()
        self._directory       = directory
        self._db_path         = db_path
        self._model           = model
        self._models_folder   = models_folder
        self._exts            = exts
        self._reindex_changed = reindex_changed
        self._log_path        = log_path
        self._num_workers     = num_workers   # 0 = auto-detect
        self._large_file_mb   = large_file_mb
        self._stop_requested  = False

    def request_stop(self):
        self._stop_requested = True

    def run(self):
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_lines: list[str] = []

        def _emit(text: str):
            self.log.emit(text)
            log_lines.append(text)

        try:
            model_to_use = self._model
            if self._models_folder:
                data_path = _model_data_path(Path(self._models_folder), self._model)
                if data_path:
                    model_to_use = data_path

            directory = Path(self._directory).resolve()
            doc_files = []
            for ext in self._exts:
                e = ext if ext.startswith(".") else f".{ext}"
                doc_files.extend(sorted(directory.rglob(f"*{e}")))

            _emit(f"Found {len(doc_files)} document(s) in '{directory}'.")
            self.progress.emit(0, len(doc_files))

            conn = db.connect(self._db_path)
            db.create_tables(conn)
            processor.prime_caches(conn)

            total     = len(doc_files)
            width     = len(str(total))
            new_count = upd_count = err_count = 0
            completed = 0   # files whose progress slot has been emitted

            # --- Pass 1: decide what to skip or process (sequential, uses DB) ---
            # Small files → parallel pool; large files → sequential isolated pool.
            to_process:     list[tuple[int, Path, bool]] = []
            to_process_seq: list[tuple[int, Path, bool]] = []
            threshold_bytes = self._large_file_mb * 1024 * 1024

            for idx, doc_path in enumerate(doc_files, start=1):
                if self._stop_requested:
                    break
                rel        = doc_path.relative_to(directory)
                file_mtime = doc_path.stat().st_mtime
                info       = db.get_document_info(conn, str(doc_path.parent), doc_path.name)

                if info is not None:
                    file_id, stored_mtime = info
                    if stored_mtime is not None and stored_mtime == file_mtime:
                        _emit(f"  [{idx:{width}}/{total}] {rel}  —  skipped (unchanged)")
                        completed += 1
                        self.progress.emit(completed, total)
                        continue
                    if not self._reindex_changed or stored_mtime is None:
                        _emit(f"  [{idx:{width}}/{total}] {rel}  —  skipped (already indexed)")
                        completed += 1
                        self.progress.emit(completed, total)
                        continue
                    db.delete_document(conn, file_id)
                    conn.commit()
                    is_update = True
                else:
                    is_update = False

                if doc_path.stat().st_size >= threshold_bytes:
                    to_process_seq.append((idx, doc_path, is_update))
                else:
                    to_process.append((idx, doc_path, is_update))

            # --- Pass 2: extract + NLP in parallel, write DB sequentially ---
            # Files whose worker process crashed are collected for isolated retry.
            broken_files: list[tuple[int, Path, bool]] = []
            # Files with more than processor._SECTION_CHARS of text, processed last
            large_docs: list[tuple[int, Path, bool, processor.LargeDocument]] = []

            def _defer_large(orig_idx, doc_path, is_update, analysis) -> bool:
                if not isinstance(analysis, processor.LargeDocument):
                    return False
                large_docs.append((orig_idx, doc_path, is_update, analysis))
                _emit(
                    f"  [{orig_idx:{width}}/{total}] {doc_path.relative_to(directory)}"
                    f"  —  {analysis.num_chars:,} characters,"
                    f" will be processed in {len(analysis.sections)} sections …"
                )
                return True

            if to_process and not self._stop_requested:
                if self._num_workers == 0:
                    num_workers = max(1, min(os.cpu_count() or 1, len(to_process), 4))
                else:
                    num_workers = max(1, min(self._num_workers, len(to_process)))
                _emit(f"  Processing {len(to_process)} file(s) with {num_workers} worker(s) …")

                with concurrent.futures.ProcessPoolExecutor(max_workers=num_workers) as executor:
                    future_map: dict[concurrent.futures.Future, tuple[int, Path, bool]] = {}
                    for i, (orig_idx, doc_path, is_update) in enumerate(to_process):
                        if self._stop_requested:
                            break
                        future_map[
                            executor.submit(processor._analyze_file, str(doc_path), model_to_use)
                        ] = (orig_idx, doc_path, is_update)
                        # Stagger the first num_workers submissions so workers
                        # load spaCy one at a time instead of all at once,
                        # avoiding a simultaneous RAM spike that triggers OOM.
                        if i < num_workers - 1:
                            time.sleep(3)

                    for future in concurrent.futures.as_completed(future_map):
                        if self._stop_requested:
                            for f in future_map:
                                f.cancel()
                            break

                        orig_idx, doc_path, is_update = future_map[future]
                        rel = doc_path.relative_to(directory)
                        label = "changed, re-indexed" if is_update else "new"

                        try:
                            analysis = future.result()
                            if _defer_large(orig_idx, doc_path, is_update, analysis):
                                continue
                            file_id = db.insert_document(
                                conn,
                                filename=doc_path.name,
                                folderpath=str(doc_path.parent),
                                size=doc_path.stat().st_size,
                                extension=doc_path.suffix.lower(),
                                mtime=doc_path.stat().st_mtime,
                            )
                            processor.write_analysis(conn, file_id, analysis)
                            conn.commit()
                            if is_update:
                                upd_count += 1
                            else:
                                new_count += 1
                            _emit(
                                f"  [{orig_idx:{width}}/{total}] {rel}"
                                f"  ok  {analysis.num_pages} page(s)  [{label}]"
                            )
                        except concurrent.futures.BrokenExecutor:
                            # A worker process crashed (OOM / segfault in a C
                            # library). The pool is now dead; all pending futures
                            # also raise BrokenExecutor. Queue this file for a
                            # clean isolated retry instead of reporting it as a
                            # permanent error.
                            broken_files.append((orig_idx, doc_path, is_update))
                            _emit(f"  [{orig_idx:{width}}/{total}] {rel}  — worker crashed, will retry …")
                        except Exception as exc:
                            conn.rollback()
                            err_count += 1
                            _emit(f"  [{orig_idx:{width}}/{total}] {rel}  ERROR: {exc}")

                        completed += 1
                        self.progress.emit(completed, total)

            # --- Pass 3: large files — sequential, one fresh pool per file ---
            if to_process_seq and not self._stop_requested:
                _emit(
                    f"  Processing {len(to_process_seq)} large file(s)"
                    f" (≥ {self._large_file_mb} MB) sequentially …"
                )
                for orig_idx, doc_path, is_update in to_process_seq:
                    if self._stop_requested:
                        break
                    rel = doc_path.relative_to(directory)
                    label = "changed, re-indexed" if is_update else "new"
                    size_mb = doc_path.stat().st_size / (1024 * 1024)
                    try:
                        with concurrent.futures.ProcessPoolExecutor(max_workers=1) as ex:
                            analysis = ex.submit(
                                processor._analyze_file, str(doc_path), model_to_use
                            ).result(timeout=300)
                        if _defer_large(orig_idx, doc_path, is_update, analysis):
                            continue
                        file_id = db.insert_document(
                            conn,
                            filename=doc_path.name,
                            folderpath=str(doc_path.parent),
                            size=doc_path.stat().st_size,
                            extension=doc_path.suffix.lower(),
                            mtime=doc_path.stat().st_mtime,
                        )
                        processor.write_analysis(conn, file_id, analysis)
                        conn.commit()
                        if is_update:
                            upd_count += 1
                        else:
                            new_count += 1
                        _emit(
                            f"  [{orig_idx:{width}}/{total}] {rel}"
                            f"  ok  {analysis.num_pages} page(s)  [{label}]"
                            f"  ({size_mb:.0f} MB, sequential)"
                        )
                    except Exception as exc:
                        conn.rollback()
                        err_count += 1
                        _emit(f"  [{orig_idx:{width}}/{total}] {rel}  ERROR: {exc}")
                    completed += 1
                    self.progress.emit(completed, total)

            # --- Pass 4: retry crash victims, one file per fresh pool ---
            # Each file gets its own ProcessPoolExecutor so that a second crash
            # on the bad file cannot break the retry run for the other files.
            if broken_files and not self._stop_requested:
                if len(broken_files) == len(to_process) and num_workers > 1:
                    _emit(
                        f"  WARNING: the entire parallel pool crashed"
                        f" ({len(broken_files)}/{len(to_process)} files affected)."
                        f" All files will be retried sequentially."
                        f" Consider reducing workers to 1 or 2 to avoid this."
                    )
                _emit(f"  Retrying {len(broken_files)} file(s) in isolated workers …")
                for orig_idx, doc_path, is_update in broken_files:
                    if self._stop_requested:
                        break
                    rel = doc_path.relative_to(directory)
                    label = "changed, re-indexed" if is_update else "new"
                    try:
                        with concurrent.futures.ProcessPoolExecutor(max_workers=1) as ex:
                            analysis = ex.submit(
                                processor._analyze_file, str(doc_path), model_to_use
                            ).result(timeout=300)
                        if _defer_large(orig_idx, doc_path, is_update, analysis):
                            continue
                        file_id = db.insert_document(
                            conn,
                            filename=doc_path.name,
                            folderpath=str(doc_path.parent),
                            size=doc_path.stat().st_size,
                            extension=doc_path.suffix.lower(),
                            mtime=doc_path.stat().st_mtime,
                        )
                        processor.write_analysis(conn, file_id, analysis)
                        conn.commit()
                        if is_update:
                            upd_count += 1
                        else:
                            new_count += 1
                        _emit(
                            f"  [{orig_idx:{width}}/{total}] {rel}"
                            f"  ok  {analysis.num_pages} page(s)  [{label}]  [retried]"
                        )
                    except Exception as exc:
                        conn.rollback()
                        err_count += 1
                        _emit(f"  [{orig_idx:{width}}/{total}] {rel}  ERROR: {exc}")

            # --- Pass 5: large texts — section by section, sections in parallel ---
            if large_docs and not self._stop_requested:
                if self._num_workers == 0:
                    sec_workers = max(1, min(os.cpu_count() or 1, 4))
                else:
                    sec_workers = max(1, self._num_workers)
                _emit(
                    f"  Processing {len(large_docs)} large text(s) in sections"
                    f" with {sec_workers} worker(s) …"
                )
                for orig_idx, doc_path, is_update, large in large_docs:
                    if self._stop_requested:
                        break
                    rel = doc_path.relative_to(directory)
                    label = "changed, re-indexed" if is_update else "new"
                    n = len(large.sections)
                    try:
                        file_id = db.insert_document(
                            conn,
                            filename=doc_path.name,
                            folderpath=str(doc_path.parent),
                            size=doc_path.stat().st_size,
                            extension=doc_path.suffix.lower(),
                            mtime=doc_path.stat().st_mtime,
                        )
                        for i, analysis in enumerate(processor.analyze_sections(
                                large.sections, model_to_use, sec_workers, timeout=900,
                                rows=large.rows), 1):
                            if self._stop_requested:
                                raise RuntimeError("stopped by user")
                            processor.write_analysis(conn, file_id, analysis)
                            self.log.emit(f"      {rel}  section {i}/{n}")
                        conn.commit()
                        if is_update:
                            upd_count += 1
                        else:
                            new_count += 1
                        _emit(
                            f"  [{orig_idx:{width}}/{total}] {rel}"
                            f"  ok  {large.num_pages} page(s)  [{label}]"
                            f"  ({large.num_chars:,} characters, {n} sections)"
                        )
                    except Exception as exc:
                        conn.rollback()
                        err_count += 1
                        _emit(f"  [{orig_idx:{width}}/{total}] {rel}  ERROR: {exc}")
                    large.sections = []   # free the text
                    completed += 1
                    self.progress.emit(completed, total)

            conn.close()

            parts = []
            if new_count:
                parts.append(f"{new_count} new")
            if upd_count:
                parts.append(f"{upd_count} updated")
            if err_count:
                parts.append(f"{err_count} errors")
            if self._stop_requested:
                summary = ("  ".join(parts) + "  stopped by user") if parts else "stopped by user"
            else:
                summary = ", ".join(parts) if parts else "no changes"
            final_msg = f"Finished. {summary}."
            _emit("")
            _emit(final_msg)

            self._write_log(now, log_lines)
            self.done.emit(True, final_msg)

        except Exception:
            tb = traceback.format_exc()
            log_lines.append(tb)
            self._write_log(now, log_lines)
            self.done.emit(False, tb)

    def _write_log(self, timestamp: str, lines: list[str]):
        try:
            with open(self._log_path, "a", encoding="utf-8") as f:
                f.write(f"\n{'='*72}\n")
                f.write(f"  {timestamp}  |  {self._db_path}\n")
                f.write(f"{'='*72}\n")
                for line in lines:
                    f.write(line + "\n")
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Settings persistence
# ---------------------------------------------------------------------------

def _load_settings() -> dict:
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_settings(data: dict):
    try:
        SETTINGS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------

class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("allmydox — indexer")
        self.resize(820, 720)
        self._worker:    _IndexWorker    | None = None
        self._dl_worker: _DownloadWorker | None = None
        self._build_ui()
        self._apply_dark_theme()
        self._load_settings()
        self._refresh_models()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(8)
        root.setContentsMargins(12, 12, 12, 12)

        # --- Source folder ---
        root.addWidget(self._section_label("Source folder"))
        root.addLayout(self._path_row(
            attr="_folder_edit",
            placeholder="Select or type a directory path…",
            browse_cb=self._browse_folder,
        ))

        root.addWidget(self._separator())

        # --- Target database ---
        root.addWidget(self._section_label("Target database"))
        root.addLayout(self._path_row(
            attr="_db_edit",
            placeholder="Select existing .db or type path for a new one…",
            browse_cb=self._browse_db,
        ))

        root.addWidget(self._separator())

        # --- Language model ---
        root.addWidget(self._section_label("Language model"))

        # Models folder row
        mf_row = QHBoxLayout()
        mf_row.addWidget(QLabel("Models folder:"))
        self._models_folder_edit = QLineEdit()
        self._models_folder_edit.setPlaceholderText(str(DEFAULT_MODELS_DIR))
        self._models_folder_edit.textChanged.connect(self._on_models_folder_changed)
        mf_row.addWidget(self._models_folder_edit)
        btn_mf = QPushButton("Browse…")
        btn_mf.setFixedWidth(90)
        btn_mf.clicked.connect(self._browse_models_folder)
        mf_row.addWidget(btn_mf)
        root.addLayout(mf_row)

        # Model list
        list_hdr = QHBoxLayout()
        list_hdr.addWidget(QLabel("Available models  (click to select):"))
        list_hdr.addStretch()
        btn_refresh = QPushButton("Refresh")
        btn_refresh.setFixedWidth(80)
        btn_refresh.clicked.connect(self._refresh_models)
        list_hdr.addWidget(btn_refresh)
        root.addLayout(list_hdr)

        self._model_list = QListWidget()
        self._model_list.setFixedHeight(130)
        self._model_list.setSelectionMode(
            QListWidget.SelectionMode.SingleSelection
        )
        root.addWidget(self._model_list)

        # Download row
        dl_row = QHBoxLayout()
        dl_row.addWidget(QLabel("Download model:"))
        self._dl_combo = QComboBox()
        self._dl_combo.setMinimumWidth(220)
        for name, label in KNOWN_MODELS.items():
            self._dl_combo.addItem(f"{name}  —  {label}", userData=name)
        dl_row.addWidget(self._dl_combo)
        self._dl_btn = QPushButton("Download")
        self._dl_btn.setFixedWidth(100)
        self._dl_btn.clicked.connect(self._download_model)
        dl_row.addWidget(self._dl_btn)
        self._dl_status = QLabel("")
        self._dl_status.setStyleSheet("color:#888; font-size:11px;")
        dl_row.addWidget(self._dl_status)
        dl_row.addStretch()
        root.addLayout(dl_row)

        root.addWidget(self._separator())

        # --- Options ---
        self._reindex_cb = QCheckBox("Re-index changed files  (detected by modification time)")
        self._reindex_cb.setChecked(True)
        root.addWidget(self._reindex_cb)

        workers_row = QHBoxLayout()
        workers_row.addWidget(QLabel("Parallel workers:"))
        self._workers_group = QButtonGroup(self)
        for label, value in [("Auto", 0), ("1", 1), ("2", 2), ("4", 4)]:
            btn = QRadioButton(label)
            btn.setProperty("worker_count", value)
            self._workers_group.addButton(btn)
            workers_row.addWidget(btn)
            if value == 0:
                btn.setChecked(True)
        workers_row.addStretch()
        root.addLayout(workers_row)

        threshold_row = QHBoxLayout()
        threshold_row.addWidget(QLabel("Sequential threshold:"))
        self._threshold_spin = QSpinBox()
        self._threshold_spin.setRange(10, 500)
        self._threshold_spin.setSingleStep(10)
        self._threshold_spin.setValue(50)
        self._threshold_spin.setSuffix(" MB")
        self._threshold_spin.setFixedWidth(90)
        threshold_row.addWidget(self._threshold_spin)
        threshold_row.addWidget(QLabel("(files larger than this are not sent to the parallel pool)"))
        threshold_row.addStretch()
        root.addLayout(threshold_row)

        # --- Start / Stop / Show log ---
        btn_row = QHBoxLayout()
        self._start_btn = QPushButton("Start indexing")
        self._start_btn.setFixedHeight(34)
        self._start_btn.clicked.connect(self._start)
        btn_row.addWidget(self._start_btn)
        self._stop_btn = QPushButton("Stop")
        self._stop_btn.setFixedHeight(34)
        self._stop_btn.setEnabled(False)
        self._stop_btn.clicked.connect(self._stop)
        btn_row.addWidget(self._stop_btn)
        btn_row.addStretch()
        self._log_btn = QPushButton("Show log file")
        self._log_btn.setFixedHeight(34)
        self._log_btn.setEnabled(False)
        self._log_btn.clicked.connect(self._show_log)
        btn_row.addWidget(self._log_btn)
        root.addLayout(btn_row)

        # --- Progress bar ---
        self._progress = QProgressBar()
        self._progress.setValue(0)
        self._progress.setTextVisible(True)
        self._progress.setFormat("%v / %m")
        root.addWidget(self._progress)

        # --- Log ---
        root.addWidget(self._section_label("Log"))
        self._log = QPlainTextEdit()
        self._log.setReadOnly(True)
        self._log.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        root.addWidget(self._log)

    def _path_row(self, attr: str, placeholder: str,
                  browse_cb) -> QHBoxLayout:
        row = QHBoxLayout()
        edit = QLineEdit()
        edit.setPlaceholderText(placeholder)
        setattr(self, attr, edit)
        row.addWidget(edit)
        btn = QPushButton("Browse…")
        btn.setFixedWidth(90)
        btn.clicked.connect(browse_cb)
        row.addWidget(btn)
        return row

    def _section_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet("font-weight:bold; font-size:12px;")
        return lbl

    def _separator(self) -> QFrame:
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color:#444;")
        return line

    def _apply_dark_theme(self):
        self.setStyleSheet("""
            QMainWindow, QWidget { background:#1e1e1e; color:#d4d4d4; }
            QLineEdit, QComboBox, QPlainTextEdit {
                background:#2d2d2d; border:1px solid #555;
                border-radius:4px; padding:4px 8px; color:#d4d4d4;
            }
            QComboBox::drop-down { border:none; }
            QListWidget {
                background:#2d2d2d; border:1px solid #555; color:#d4d4d4;
            }
            QListWidget::item:hover    { background:#3a3a3a; }
            QListWidget::item:selected { background:#264f78; color:#ffffff; }
            QPushButton {
                background:#2d2d2d; border:1px solid #555;
                border-radius:4px; padding:4px 12px; color:#d4d4d4;
            }
            QPushButton:hover    { background:#3a3a3a; }
            QPushButton:disabled { color:#666; }
            QProgressBar {
                background:#2d2d2d; border:1px solid #555;
                border-radius:4px; text-align:center; color:#d4d4d4;
            }
            QProgressBar::chunk { background:#264f78; border-radius:3px; }
            QFrame[frameShape="4"] { color:#444; }
        """)

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------

    def _load_settings(self):
        s = _load_settings()
        if s.get("source_folder"):
            self._folder_edit.setText(s["source_folder"])
        if s.get("db_path"):
            self._db_edit.setText(s["db_path"])
            lp = _log_path(s["db_path"])
            if lp.exists():
                self._current_log_path = lp
                self._log_btn.setEnabled(True)
        mf = s.get("models_folder") or str(DEFAULT_MODELS_DIR)
        self._models_folder_edit.setText(mf)
        self._last_model = s.get("model", "")
        saved_workers = s.get("workers", 0)
        for btn in self._workers_group.buttons():
            if btn.property("worker_count") == saved_workers:
                btn.setChecked(True)
                break
        self._threshold_spin.setValue(s.get("large_file_mb", 50))

    def _save_current_settings(self):
        _save_settings({
            "source_folder":  self._folder_edit.text(),
            "db_path":        self._db_edit.text(),
            "models_folder":  self._models_folder_edit.text(),
            "model":          self._selected_model(),
            "workers":        self._selected_workers(),
            "large_file_mb":  self._selected_threshold(),
        })

    # ------------------------------------------------------------------
    # Model list
    # ------------------------------------------------------------------

    def _models_folder_path(self) -> Path:
        t = self._models_folder_edit.text().strip()
        return Path(t) if t else DEFAULT_MODELS_DIR

    def _on_models_folder_changed(self):
        self._refresh_models()

    def _refresh_models(self):
        folder   = self._models_folder_path()
        in_folder = _folder_models(folder)
        in_system = _system_models()

        # Merge: prefer folder entry, then system
        seen:  set[str]   = set()
        items: list[tuple[str, str]] = []   # (model_name, source_label)
        for m in in_folder:
            if m not in seen:
                seen.add(m)
                items.append((m, "models folder"))
        for m in in_system:
            if m not in seen:
                seen.add(m)
                items.append((m, "system"))

        self._model_list.clear()
        prev = self._last_model if hasattr(self, "_last_model") else ""

        for name, source in items:
            label = KNOWN_MODELS.get(name, "")
            display = f"{name}  —  {label}" if label else name
            display += f"   [{source}]"
            item = QListWidgetItem(display)
            item.setData(Qt.ItemDataRole.UserRole, name)
            if source == "system":
                item.setForeground(QColor("#aaaaaa"))
            self._model_list.addItem(item)
            if name == prev:
                self._model_list.setCurrentItem(item)

        if self._model_list.currentItem() is None and self._model_list.count():
            self._model_list.setCurrentRow(0)

        if not items:
            placeholder = QListWidgetItem("No models found — download one below")
            placeholder.setForeground(QColor("#666666"))
            placeholder.setFlags(Qt.ItemFlag.NoItemFlags)
            self._model_list.addItem(placeholder)

    def _selected_model(self) -> str:
        item = self._model_list.currentItem()
        if item is None:
            return ""
        return item.data(Qt.ItemDataRole.UserRole) or ""

    def _selected_workers(self) -> int:
        btn = self._workers_group.checkedButton()
        return btn.property("worker_count") if btn else 0

    def _selected_threshold(self) -> int:
        return self._threshold_spin.value()

    # ------------------------------------------------------------------
    # Browse dialogs
    # ------------------------------------------------------------------

    def _browse_folder(self):
        path = QFileDialog.getExistingDirectory(
            self, "Select source folder",
            self._folder_edit.text() or str(Path.home()),
        )
        if path:
            self._folder_edit.setText(path)

    def _browse_db(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Select or create database",
            self._db_edit.text() or str(Path.home()),
            "SQLite databases (*.db);;All files (*)",
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if path:
            self._db_edit.setText(path)

    def _browse_models_folder(self):
        path = QFileDialog.getExistingDirectory(
            self, "Select models folder",
            self._models_folder_edit.text() or str(Path.home()),
        )
        if path:
            self._models_folder_edit.setText(path)

    # ------------------------------------------------------------------
    # Download
    # ------------------------------------------------------------------

    def _download_model(self):
        if self._dl_worker and self._dl_worker.isRunning():
            return
        model = self._dl_combo.currentData()
        if not model:
            return
        folder = self._models_folder_path()
        self._dl_btn.setEnabled(False)
        self._dl_status.setText("Downloading…")

        self._dl_worker = _DownloadWorker(model, folder)
        self._dl_worker.log.connect(self._log_line)
        self._dl_worker.done.connect(self._on_download_done)
        self._dl_worker.start()

    def _on_download_done(self, success: bool, message: str):
        self._dl_btn.setEnabled(True)
        self._dl_status.setText("Done." if success else "Failed.")
        self._log_line(message)
        if success:
            self._refresh_models()

    # ------------------------------------------------------------------
    # Start / Stop
    # ------------------------------------------------------------------

    def _start(self):
        folder   = self._folder_edit.text().strip()
        db_path  = self._db_edit.text().strip()
        model    = self._selected_model()

        if not folder or not Path(folder).is_dir():
            self._log_line("ERROR: please select a valid source folder.")
            return
        if not db_path:
            self._log_line("ERROR: please specify a target database path.")
            return
        if not model:
            self._log_line("ERROR: please select a language model from the list.")
            return

        self._save_current_settings()
        self._log.clear()
        self._progress.setValue(0)
        self._progress.setMaximum(1)
        self._start_btn.setEnabled(False)
        self._stop_btn.setEnabled(True)

        mf = self._models_folder_edit.text().strip()
        self._current_log_path = _log_path(db_path)
        self._worker = _IndexWorker(
            folder, db_path, model, mf,
            ["pdf", "doc", "docx", "xls", "xlsx", "txt", "html", "htm"],
            reindex_changed=self._reindex_cb.isChecked(),
            log_path=str(self._current_log_path),
            num_workers=self._selected_workers(),
            large_file_mb=self._selected_threshold(),
        )
        self._worker.log.connect(self._log_line)
        self._worker.progress.connect(self._on_progress)
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _stop(self):
        if self._worker and self._worker.isRunning():
            self._worker.request_stop()
            self._worker.wait()   # waits for the current document to finish
        self._set_idle()

    def closeEvent(self, event):
        # Ensure worker finishes cleanly before the window disappears
        if self._worker and self._worker.isRunning():
            self._worker.request_stop()
            self._worker.wait()
        event.accept()

    def _on_progress(self, current: int, total: int):
        self._progress.setMaximum(total)
        self._progress.setValue(current)

    def _on_done(self, success: bool, message: str):
        self._log_line("")
        self._log_line(message)
        self._set_idle()

    def _set_idle(self):
        self._start_btn.setEnabled(True)
        self._stop_btn.setEnabled(False)
        lp = getattr(self, "_current_log_path", None)
        if lp and Path(lp).exists():
            self._log_btn.setEnabled(True)

    def _show_log(self):
        lp = getattr(self, "_current_log_path", None)
        if lp and Path(lp).exists():
            _open_file(Path(lp))
        # Also check log next to the currently selected db
        elif self._db_edit.text().strip():
            lp = _log_path(self._db_edit.text().strip())
            if lp.exists():
                _open_file(lp)

    def _log_line(self, text: str):
        self._log.appendPlainText(text)
        self._log.moveCursor(QTextCursor.MoveOperation.End)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
