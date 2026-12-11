import json
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from app.services.ingestion import IngestionError, parse_file_to_dataframe


def test_csv_semicolon_and_encoding_detection(tmp_path: Path):
    p = tmp_path / "semi.csv"
    p.write_text("id;region;amount\n1;North;100.5\n2;South;250.0\n", encoding="utf-8")
    df, meta = parse_file_to_dataframe(p, ".csv")
    assert meta["delimiter"] == ";"
    assert list(df.columns) == ["id", "region", "amount"]
    assert len(df) == 2
    assert float(df["amount"].sum()) == pytest.approx(350.5)


def test_excel_multisheet_selection(tmp_path: Path):
    p = tmp_path / "workbook.xlsx"
    with pd.ExcelWriter(p, engine="openpyxl") as writer:
        pd.DataFrame({"a": [1, 2]}).to_excel(writer, sheet_name="First", index=False)
        pd.DataFrame({"city": ["NYC", "LA"], "rev": [500, 700]}).to_excel(writer, sheet_name="Sales", index=False)

    df, meta = parse_file_to_dataframe(p, ".xlsx", selected_sheet="Sales")
    assert meta["available_sheets"] == ["First", "Sales"]
    assert meta["selected_sheet"] == "Sales"
    assert list(df.columns) == ["city", "rev"]
    assert df["rev"].sum() == 1200


def test_json_and_sqlite_ingestion(tmp_path: Path):
    jp = tmp_path / "records.json"
    jp.write_text(json.dumps({"data": [{"k": "A", "v": 10}, {"k": "B", "v": 20}]}), encoding="utf-8")
    df_json, _ = parse_file_to_dataframe(jp, ".json")
    assert len(df_json) == 2
    assert df_json["v"].sum() == 30

    sp = tmp_path / "sample.sqlite"
    conn = sqlite3.connect(sp)
    conn.execute("CREATE TABLE orders (id INTEGER, total REAL);")
    conn.execute("INSERT INTO orders VALUES (1, 99.5), (2, 100.5);")
    conn.commit()
    conn.close()

    df_sql, meta = parse_file_to_dataframe(sp, ".sqlite")
    assert meta["selected_sheet"] == "orders"
    assert df_sql["total"].sum() == pytest.approx(200.0)


def test_empty_and_malformed_files_raise_clean_errors(tmp_path: Path):
    empty_p = tmp_path / "empty.csv"
    empty_p.write_bytes(b"")
    with pytest.raises(IngestionError, match="empty"):
        parse_file_to_dataframe(empty_p, ".csv")

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(IngestionError):
        parse_file_to_dataframe(bad_json, ".json")

    bad_ext = tmp_path / "script.exe"
    bad_ext.write_bytes(b"MZ")
    with pytest.raises(IngestionError, match="Unsupported"):
        parse_file_to_dataframe(bad_ext, ".exe")
