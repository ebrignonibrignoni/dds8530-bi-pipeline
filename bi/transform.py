"""
Transform: load the raw API records and the state reference CSV into a SQL database with
SQLAlchemy, join them with SQL, then clean and enrich the result with pandas.
Outputs: table awards_clean in the database and a cleaning report.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

from bi.config import DB_URL, FISCAL_YEAR, RAW, REFERENCE, RESULTS, get_logger

log = get_logger("transform")
SIZE_BANDS = [0, 250_000, 1_000_000, 10_000_000, np.inf]
SIZE_LABELS = ["Under $250K", "$250K to $1M", "$1M to $10M", "Over $10M"]
SUBSECTORS = {"236": "Construction of buildings", "237": "Heavy and civil engineering", "238": "Specialty trade contractors"}


def flatten(records):
    rows = []
    for r in records:
        naics = r.get("NAICS")
        code, desc = (naics.get("code"), naics.get("description")) if isinstance(naics, dict) else (naics, None)
        rows.append({"award_id": r.get("Award ID"), "recipient": r.get("Recipient Name"),
                     "amount": r.get("Award Amount"), "start_date": r.get("Start Date"), "end_date": r.get("End Date"),
                     "agency": r.get("Awarding Agency"), "sub_agency": r.get("Awarding Sub Agency"),
                     "award_type": r.get("Contract Award Type"), "naics_code": code, "naics_description": desc,
                     "state_code": r.get("Place of Performance State Code"), "description": r.get("Description"),
                     "internal_id": r.get("generated_internal_id") or r.get("internal_id")})
    return pd.DataFrame(rows)


def stage(raw_df, engine):
    """Load raw records (API) and the reference table (CSV) into SQL staging tables."""
    raw_df.to_sql("stg_awards", engine, if_exists="replace", index=False)
    pd.read_csv(REFERENCE / "state_regions.csv").to_sql("ref_state_regions", engine, if_exists="replace", index=False)


def extract_sql(engine):
    """Extract from the SQL source: join awards to the region reference."""
    q = text("""SELECT a.*, r.state_name, r.census_region, r.census_division
                FROM stg_awards a LEFT JOIN ref_state_regions r ON a.state_code = r.state_code""")
    with engine.connect() as c:
        return pd.read_sql(q, c)


def clean(df):
    rep = {"rows_in": len(df), "columns_in": df.shape[1]}
    df = df.copy()
    for c in ("recipient", "agency", "sub_agency", "award_type", "naics_description", "description", "state_code"):
        df[c] = df[c].astype("string").str.strip().replace("", pd.NA)
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    df["start_date"] = pd.to_datetime(df["start_date"], errors="coerce")
    df["end_date"] = pd.to_datetime(df["end_date"], errors="coerce")
    n = len(df); df = df.drop_duplicates("award_id"); rep["duplicate_awards_removed"] = n - len(df)
    n = len(df); df = df[df["amount"] > 0]; rep["zero_or_negative_amounts_removed"] = n - len(df)
    n = len(df); df = df.dropna(subset=["start_date", "end_date", "agency", "naics_code"])
    rep["missing_key_fields_removed"] = n - len(df)
    n = len(df); df = df[df["end_date"] >= df["start_date"]]; rep["end_before_start_removed"] = n - len(df)
    rep["missing_state_labeled_unknown"] = int(df["census_region"].isna().sum())
    df["state_code"] = df["state_code"].fillna("Unknown")
    for c in ("state_name", "census_region", "census_division"):
        df[c] = df[c].fillna("Unknown")
    df["naics_code"] = df["naics_code"].astype(str).str[:6]
    df["naics_subsector"] = df["naics_code"].str[:3].map(SUBSECTORS).fillna("Other construction")
    df["duration_days"] = (df["end_date"] - df["start_date"]).dt.days
    df["start_month"] = df["start_date"].dt.to_period("M").dt.to_timestamp()
    df["fiscal_year"] = df["start_date"].dt.year + (df["start_date"].dt.month >= 10).astype(int)
    df["award_size_band"] = pd.cut(df["amount"], SIZE_BANDS, labels=SIZE_LABELS, right=False).astype(str)
    df["high_value"] = (df["amount"] >= 1_000_000).astype(int)
    rep.update(rows_out=len(df), columns_out=df.shape[1])
    return df.reset_index(drop=True), rep


def transform(raw_path: Path = None, engine=None):
    raw_path = raw_path or RAW / f"usaspending_construction_fy{FISCAL_YEAR}.json"
    engine = engine or create_engine(DB_URL)
    raw = flatten(json.loads(raw_path.read_text()))
    stage(raw, engine)
    df, rep = clean(extract_sql(engine))
    df.to_sql("awards_clean", engine, if_exists="replace", index=False)
    (RESULTS / "cleaning_report.json").write_text(json.dumps(rep, indent=2))
    log.info("Cleaning report: %s", rep)
    return df, rep
