"""
loader.py  (Pipeline stages 1 and 2: Load and Standardize)
"""
from pathlib import Path
import pandas as pd

from .errors import DataError


def load_csv(path):
    """Stage 1: read a CSV file and give a readable error if it fails."""
    path = Path(path)
    if not path.exists():
        raise DataError(
            f"File not found: {path.name}. Download the dataset and place the CSV "
            f"file inside the data/ folder (see README.md)."
        )
    try:
        df = pd.read_csv(path)
    except pd.errors.EmptyDataError:
        raise DataError(f"{path.name} is empty.")
    except pd.errors.ParserError as err:
        raise DataError(f"{path.name} could not be read as CSV: {err}")
    if df.empty:
        raise DataError(f"{path.name} has no rows.")
    return df


def check_columns(df, cols, file_label):
    """Stage 1: make sure the required columns exist."""
    missing = [name for name in cols.values() if name not in df.columns]
    if missing:
        raise DataError(
            f"{file_label} is missing required column(s) {missing}. "
            f"Columns found: {list(df.columns)}. Edit config.py if the names differ."
        )


def standardize(df, cols, date_format, file_label, log):
    """
    Stage 2: rename columns, convert numbers and dates.
    Rows that cannot be converted are counted in the log and removed.
    """
    check_columns(df, cols, file_label)
    out = df[[cols["id"], cols["time"], cols["value"]]].copy()
    out.columns = ["id", "time", "value"]
    rows_in = len(out)

    # numbers
    out["id"] = pd.to_numeric(out["id"], errors="coerce")
    out["value"] = pd.to_numeric(out["value"], errors="coerce")

    # dates: try the documented format first, then let pandas guess
    parsed = pd.to_datetime(out["time"], format=date_format, errors="coerce")
    if parsed.isna().mean() > 0.5:
        parsed = pd.to_datetime(out["time"], errors="coerce")
    out["time"] = parsed

    bad_time = int(out["time"].isna().sum())
    bad_id = int(out["id"].isna().sum())
    bad_value = int(out["value"].isna().sum())

    out = out.dropna(subset=["id", "time"])
    out["id"] = out["id"].astype("int64")

    log["conversions"].append({
        "file": file_label,
        "rows_in": rows_in,
        "failed_time": bad_time,
        "failed_id": bad_id,
        "failed_value": bad_value,
        "rows_out": len(out),
    })
    if out.empty:
        raise DataError(f"{file_label}: no rows left after converting dates and IDs.")
    return out
