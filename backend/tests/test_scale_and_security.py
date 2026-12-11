from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app.ai.operation_registry import execute_validated_operation
from app.analytics.filtering import apply_filters
from app.schemas import FilterCondition, FilterGroup
from app.services.ingestion import parse_file_to_dataframe
from app.services.sample_data import SAMPLE_CATALOG, build_sample_dataframe


def test_all_eight_sample_datasets_build_cleanly():
    assert len(SAMPLE_CATALOG) == 8
    for item in SAMPLE_CATALOG:
        df = build_sample_dataframe(item["key"])
        assert len(df) >= 200
        assert len(df.columns) >= 5


def test_and_or_filtering_accuracy():
    df = pd.DataFrame({
        "region": ["North", "South", "East", "West"],
        "sales": [100, 250, 400, 150],
        "cat": ["A", "B", "A", "B"],
    })
    fg_and = FilterGroup(
        logic="AND",
        conditions=[
            FilterCondition(column="cat", operator="eq", value="A"),
            FilterCondition(column="sales", operator="gt", value=200),
        ],
    )
    res_and, notes = apply_filters(df, fg_and)
    assert len(res_and) == 1
    assert res_and.iloc[0]["region"] == "East"
    assert len(notes) == 2

    fg_or = FilterGroup(
        logic="OR",
        conditions=[
            FilterCondition(column="region", operator="eq", value="North"),
            FilterCondition(column="sales", operator="gte", value=400),
        ],
    )
    res_or, _ = apply_filters(df, fg_or)
    assert len(res_or) == 2


def test_operation_registry_blocks_unapproved_operations():
    df = pd.DataFrame({"a": [1, 2, 3]})
    with pytest.raises(ValueError, match="not in the approved"):
        execute_validated_operation(df, "exec_python", {"code": "import os"})


def test_large_csv_dataset_ingestion_and_profiling(tmp_path: Path):
    n = 60000
    rng = np.random.default_rng(1)
    big_df = pd.DataFrame({
        "id": np.arange(n),
        "segment": rng.choice(["Enterprise", "SMB", "Consumer"], size=n),
        "amount": np.round(rng.uniform(10.0, 5000.0, size=n), 2),
    })
    p = tmp_path / "large_60k.csv"
    big_df.to_csv(p, index=False)

    parsed, _ = parse_file_to_dataframe(p, ".csv")
    assert len(parsed) == n
    assert float(parsed["amount"].sum()) == pytest.approx(float(big_df["amount"].sum()), rel=1e-4)
