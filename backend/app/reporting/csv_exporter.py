from pathlib import Path
import pandas as pd


def export_csv_report(output_path: Path, df: pd.DataFrame) -> Path:
    df.to_csv(output_path, index=False, encoding="utf-8")
    return output_path
