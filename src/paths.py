"""Filesystem layout helpers.

All paths are resolved from the repository root with ``pathlib`` so the
pipeline behaves the same on Windows (incl. OneDrive-redirected folders) and
macOS. The raw CSVs are looked up in ``data/csv/`` first and ``./csv/`` second,
so reviewers can unzip the assignment either way.
"""
from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("PYTHONUTF8", "1")

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
MAPPINGS_DIR = ROOT / "mappings"
OUTPUTS_DIR = ROOT / "outputs"
BUILD_DIR = ROOT / "build"
UI_DIR = ROOT / "ui"
APP_FILENAME = "MacGregor-Quote-Audit.html"

CSV_FILES = (
    "quote_lines.csv",
    "customers.csv",
    "account_classification.csv",
    "vessels.csv",
    "installed_equipment.csv",
    "stock.csv",
    "plants.csv",
)


def csv_dir() -> Path:
    """Return the folder holding the seven raw CSVs.

    Order: ``$MACGREGOR_CSV_DIR`` (explicit override), ``data/csv/``, ``./csv/``
    (relative to the repo root), ``./csv/`` (relative to the working directory).
    """
    candidates: list[Path] = []
    override = os.environ.get("MACGREGOR_CSV_DIR")
    if override:
        candidates.append(Path(override))
    candidates += [DATA_DIR / "csv", ROOT / "csv", Path.cwd() / "csv"]
    for cand in candidates:
        if (cand / "quote_lines.csv").is_file():
            return cand.resolve()
    tried = ", ".join(str(c) for c in candidates)
    raise FileNotFoundError(f"Could not find quote_lines.csv. Looked in: {tried}")


def hypotheses_csv() -> Path:
    """Return the path to ``hypotheses.csv`` (``data/`` first, then repo root)."""
    for cand in (DATA_DIR / "hypotheses.csv", ROOT / "hypotheses.csv", csv_dir().parent / "hypotheses.csv"):
        if cand.is_file():
            return cand
    raise FileNotFoundError("hypotheses.csv not found next to the CSV folder")


def ensure_dirs() -> None:
    for d in (MAPPINGS_DIR, OUTPUTS_DIR, BUILD_DIR):
        d.mkdir(parents=True, exist_ok=True)
