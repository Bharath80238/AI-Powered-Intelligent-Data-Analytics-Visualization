import csv
import io
import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import chardet
import openpyxl
import pandas as pd
import polars as pl
from sqlalchemy import create_engine, text

from app.core.config import get_settings
from app.core.storage import check_memory_budget


SUPPORTED_EXTENSIONS = {
    ".csv",
    ".tsv",
    ".txt",
    ".xlsx",
    ".xls",
    ".json",
    ".jsonl",
    ".parquet",
    ".sqlite",
    ".db",
    ".sqlite3",
}


class IngestionError(Exception):
    def __init__(self, message: str, detail: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.detail = detail


def detect_encoding(raw_bytes: bytes) -> str:
    if not raw_bytes:
        return "utf-8"
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    sample = raw_bytes[:65536]
    detected = chardet.detect(sample)
    enc = detected.get("encoding") or "utf-8"
    conf = detected.get("confidence") or 0
    if conf < 0.5:
        try:
            sample.decode("utf-8")
            return "utf-8"
        except UnicodeDecodeError:
            return "latin-1"
    return enc


def detect_delimiter(text_sample: str, ext: str) -> str:
    if ext == ".tsv":
        return "\t"
    lines = [ln for ln in text_sample.splitlines()[:30] if ln.strip()]
    if not lines:
        return ","
    sample = "\n".join(lines)
    candidates = [",", "\t", ";", "|"]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t;|")
        if dialect.delimiter in candidates:
            return dialect.delimiter
    except Exception:
        pass
    best_delim = ","
    best_score = -1.0
    for d in candidates:
        counts = [ln.count(d) for ln in lines[:10]]
        if max(counts) == 0:
            continue
        non_zero = sum(1 for c in counts if c > 0)
        consistency = 1.0 / (1.0 + (max(counts) - min(counts)))
        score = non_zero * consistency * (sum(counts) / len(counts))
        if score > best_score:
            best_score = score
            best_delim = d
    return best_delim


def detect_header_row(rows: List[List[str]]) -> int:
    """Detect the most likely header row index among the first few lines."""
    if not rows:
        return 0
    best_idx = 0
    best_score = -1.0
    for idx, row in enumerate(rows[:10]):
        non_empty = [c.strip() for c in row if c is not None and str(c).strip() != ""]
        if len(non_empty) < 2 and len(row) > 1:
            continue
        # Header rows tend to be mostly non-numeric strings with unique values
        non_numeric = 0
        for val in non_empty:
            try:
                float(val.replace(",", ""))
            except ValueError:
                non_numeric += 1
        uniqueness = len(set(non_empty)) / max(len(non_empty), 1)
        completeness = len(non_empty) / max(len(row), 1)
        score = (non_numeric / max(len(non_empty), 1)) * 2.0 + uniqueness + completeness
        if score > best_score:
            best_score = score
            best_idx = idx
    return best_idx


def _clean_columns(df: pd.DataFrame) -> pd.DataFrame:
    seen: Dict[str, int] = {}
    new_cols: List[str] = []
    for i, col in enumerate(df.columns):
        name = str(col).strip() if col is not None and str(col).strip() != "" else f"column_{i + 1}"
        if name.startswith("Unnamed:"):
            name = f"column_{i + 1}"
        if name in seen:
            seen[name] += 1
            new_cols.append(f"{name}_{seen[name]}")
        else:
            seen[name] = 0
            new_cols.append(name)
    df.columns = new_cols
    return df


def inspect_excel_sheets(file_path: Path, ext: str) -> List[str]:
    try:
        if ext == ".xlsx":
            wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
            sheets = list(wb.sheetnames)
            wb.close()
            return sheets
        xl = pd.ExcelFile(file_path)
        return [str(s) for s in xl.sheet_names]
    except Exception as exc:
        raise IngestionError(
            "Unable to inspect Excel workbook sheets. The file may be corrupted or password-protected.",
            str(exc),
        )


def inspect_sqlite_tables(file_path: Path) -> List[str]:
    try:
        conn = sqlite3.connect(f"file:{file_path}?mode=ro", uri=True)
        cur = conn.cursor()
        cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
        )
        tables = [row[0] for row in cur.fetchall()]
        conn.close()
        return tables
    except Exception as exc:
        raise IngestionError(
            "Unable to read SQLite database file. Ensure it is a valid SQLite database.",
            str(exc),
        )


def parse_file_to_dataframe(
    file_path: Path,
    file_format: str,
    selected_sheet: Optional[str] = None,
    delimiter: Optional[str] = None,
    encoding: Optional[str] = None,
    header_row: Optional[int] = None,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Parse any supported dataset file into a Pandas DataFrame plus metadata."""
    settings = get_settings()
    if not file_path.exists():
        raise IngestionError("Uploaded file was not found on disk.")

    file_size = file_path.stat().st_size
    if file_size == 0:
        raise IngestionError("The uploaded file is empty (0 bytes).")
    if file_size > settings.max_upload_bytes:
        raise IngestionError(
            f"File size ({file_size / (1024*1024):.1f} MB) exceeds the {settings.MAX_UPLOAD_SIZE_MB} MB upload limit."
        )

    ok_mem, mem_info = check_memory_budget(file_size * 4)
    if not ok_mem:
        raise IngestionError(
            f"Insufficient available memory ({mem_info['available_mb']} MB free) to safely load this dataset.",
            json.dumps(mem_info),
        )

    ext = file_format.lower()
    if not ext.startswith("."):
        ext = f".{ext}"
    if ext not in SUPPORTED_EXTENSIONS:
        raise IngestionError(
            f"Unsupported file format '{ext}'. Supported formats: {', '.join(sorted(SUPPORTED_EXTENSIONS))}."
        )

    meta: Dict[str, Any] = {
        "encoding": encoding,
        "delimiter": delimiter,
        "header_row": header_row if header_row is not None else 0,
        "available_sheets": None,
        "selected_sheet": selected_sheet,
    }

    try:
        if ext in {".csv", ".tsv", ".txt"}:
            with open(file_path, "rb") as f:
                head_bytes = f.read(131072)
            enc = encoding or detect_encoding(head_bytes)
            text_sample = head_bytes.decode(enc, errors="replace")
            delim = delimiter or detect_delimiter(text_sample, ext)

            # Inspect top rows for header detection if not specified
            if header_row is None:
                preview_rows = list(csv.reader(io.StringIO(text_sample), delimiter=delim))[:10]
                hdr = detect_header_row(preview_rows)
            else:
                hdr = header_row

            meta["encoding"] = enc
            meta["delimiter"] = delim
            meta["header_row"] = hdr

            large_bytes = settings.LARGE_DATASET_THRESHOLD_MB * 1024 * 1024
            if file_size >= large_bytes and hdr == 0:
                try:
                    pl_df = pl.read_csv(
                        file_path,
                        separator=delim,
                        encoding="utf8-lossy" if "utf" in enc.lower() else "latin1",
                        infer_schema_length=2000,
                        ignore_errors=True,
                    )
                    df = pl_df.to_pandas()
                except Exception:
                    chunks = pd.read_csv(
                        file_path,
                        sep=delim,
                        encoding=enc,
                        header=hdr,
                        chunksize=settings.CHUNK_SIZE_ROWS,
                        on_bad_lines="skip",
                        low_memory=False,
                    )
                    collected = []
                    total_rows = 0
                    for chunk in chunks:
                        collected.append(chunk)
                        total_rows += len(chunk)
                        if total_rows >= settings.MAX_IN_MEMORY_ROWS:
                            break
                    df = pd.concat(collected, ignore_index=True) if collected else pd.DataFrame()
            else:
                df = pd.read_csv(
                    file_path,
                    sep=delim,
                    encoding=enc,
                    header=hdr,
                    on_bad_lines="skip",
                    low_memory=False,
                )

        elif ext in {".xlsx", ".xls"}:
            sheets = inspect_excel_sheets(file_path, ext)
            if not sheets:
                raise IngestionError("Excel workbook contains no readable sheets.")
            target_sheet = selected_sheet if selected_sheet in sheets else sheets[0]
            meta["available_sheets"] = sheets
            meta["selected_sheet"] = target_sheet
            hdr = header_row if header_row is not None else 0
            meta["header_row"] = hdr
            engine = "openpyxl" if ext == ".xlsx" else "xlrd"
            df = pd.read_excel(file_path, sheet_name=target_sheet, header=hdr, engine=engine)

        elif ext == ".json":
            with open(file_path, "rb") as f:
                raw = f.read()
            enc = encoding or detect_encoding(raw)
            meta["encoding"] = enc
            parsed = json.loads(raw.decode(enc))
            if isinstance(parsed, list):
                df = pd.json_normalize(parsed)
            elif isinstance(parsed, dict):
                # Find first list-of-dicts value if nested under a root key (e.g. {"data": [...]})
                list_keys = [k for k, v in parsed.items() if isinstance(v, list) and len(v) > 0]
                if list_keys:
                    df = pd.json_normalize(parsed[list_keys[0]])
                else:
                    df = pd.json_normalize([parsed])
            else:
                raise IngestionError("JSON file does not contain tabular array or object records.")

        elif ext == ".jsonl":
            with open(file_path, "rb") as f:
                head = f.read(65536)
            enc = encoding or detect_encoding(head)
            meta["encoding"] = enc
            df = pd.read_json(file_path, lines=True, encoding=enc)

        elif ext == ".parquet":
            df = pd.read_parquet(file_path)

        elif ext in {".sqlite", ".db", ".sqlite3"}:
            tables = inspect_sqlite_tables(file_path)
            if not tables:
                raise IngestionError("SQLite database contains no tables.")
            target_table = selected_sheet if selected_sheet in tables else tables[0]
            meta["available_sheets"] = tables
            meta["selected_sheet"] = target_table
            conn = sqlite3.connect(f"file:{file_path}?mode=ro", uri=True)
            # Safely quote identifier
            quoted = '"' + target_table.replace('"', '""') + '"'
            df = pd.read_sql_query(f"SELECT * FROM {quoted}", conn)
            conn.close()

        else:
            raise IngestionError(f"Unsupported format: {ext}")

    except IngestionError:
        raise
    except Exception as exc:
        raise IngestionError(
            f"Failed to parse {ext} file as a valid tabular dataset: {exc}",
            str(exc),
        )

    if df is None or df.empty or len(df.columns) == 0:
        raise IngestionError("The parsed file contains no rows or columns to analyze.")

    df = _clean_columns(df)
    return df, meta


def load_from_sql_connection(connection_url: str, query_or_table: str) -> pd.DataFrame:
    """Safely load a read-only SELECT query or table from a configured SQL database."""
    cleaned = query_or_table.strip()
    lowered = cleaned.lower()
    forbidden = ("drop ", "delete ", "update ", "insert ", "alter ", "truncate ", "create ", "grant ")
    if any(tok in lowered for tok in forbidden):
        raise IngestionError("Only read-only SELECT queries or table names are permitted.")

    try:
        engine = create_engine(connection_url, pool_pre_ping=True)
        with engine.connect() as conn:
            if lowered.startswith("select "):
                df = pd.read_sql_query(text(cleaned), conn)
            else:
                # Treat as table name (alphanumeric + underscore + dot only)
                if not all(c.isalnum() or c in {"_", "."} for c in cleaned):
                    raise IngestionError("Invalid table name specified.")
                df = pd.read_sql_table(cleaned, conn)
        if df.empty:
            raise IngestionError("Query returned zero rows.")
        return _clean_columns(df)
    except IngestionError:
        raise
    except Exception as exc:
        raise IngestionError(f"SQL database import failed: {exc}")
