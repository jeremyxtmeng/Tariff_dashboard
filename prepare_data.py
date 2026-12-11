"""Convert the duty table CSV into a compact Parquet file for the dashboard.

Run once locally:  python dashboard/prepare_data.py
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
SRC = ROOT.parent / "old_app" / "10_duty_table_extended.csv.gz"
OUT = ROOT / "data" / "duty_table.parquet"

df = pd.read_csv(
    SRC,
    dtype={"iso": str, "hs10": str, "cat": str, "sources": str},
    usecols=["iso", "hs10", "cat", "date", "col1_duty", "temporary_duty", "total_duty", "sources"],
)
df["date"] = pd.to_datetime(df["date"])
for c in ["col1_duty", "temporary_duty", "total_duty"]:
    df[c] = df[c].astype("float32")

# Sorted by (iso, hs10) so row-group statistics let the app read only matching rows
df = df.sort_values(["iso", "hs10", "date"]).reset_index(drop=True)

OUT.parent.mkdir(parents=True, exist_ok=True)
df.to_parquet(OUT, index=False, compression="zstd", row_group_size=50_000)
print(f"Wrote {len(df):,} rows to {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")
