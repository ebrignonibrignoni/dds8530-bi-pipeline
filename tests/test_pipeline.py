"""Offline tests with synthetic API records (no network needed)."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import create_engine

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bi import extract, model, transform  # noqa: E402


def fake_records(n=600, seed=1):
    rng = np.random.default_rng(seed)
    agencies = ["Department of Defense", "Department of Veterans Affairs", "General Services Administration"]
    states = ["CA", "TX", "VA", "IL", None]
    recs = []
    for i in range(n):
        dur = int(rng.integers(10, 900))
        amt = float(np.exp(10 + dur / 250 + rng.normal(0, 1)))
        recs.append({"Award ID": f"W{i:05d}", "Recipient Name": f" Firm {i % 50} ", "Award Amount": amt,
                     "Start Date": "2025-01-15", "End Date": str((pd.Timestamp("2025-01-15") + pd.Timedelta(days=dur)).date()),
                     "Awarding Agency": agencies[i % 3], "Awarding Sub Agency": "Sub", "Contract Award Type": "DEFINITIVE CONTRACT",
                     "NAICS": {"code": ["236220", "237310", "238220"][i % 3], "description": "x"},
                     "Place of Performance State Code": states[i % 5], "Description": "WORK", "generated_internal_id": str(i)})
    recs += [dict(recs[0]), {**recs[1], "Award ID": "NEG", "Award Amount": -5.0},
             {**recs[2], "Award ID": "BAD", "End Date": "2024-01-01"}]
    return recs


def test_fiscal_months_cover_october_to_september():
    m = list(extract.months(2025))
    assert m[0] == ("2024-10-01", "2024-10-31") and m[-1] == ("2025-09-01", "2025-09-30") and len(m) == 12


def test_transform_cleans_and_joins(tmp_path, monkeypatch):
    p = tmp_path / "raw.json"; p.write_text(json.dumps(fake_records()))
    monkeypatch.setattr(transform, "RESULTS", tmp_path)
    df, rep = transform.transform(p, create_engine(f"sqlite:///{tmp_path/'w.db'}"))
    assert rep["duplicate_awards_removed"] == 1 and rep["zero_or_negative_amounts_removed"] == 1
    assert rep["end_before_start_removed"] == 1 and rep["rows_out"] == 600
    assert set(df.census_region) >= {"West", "South", "Midwest", "Unknown"}
    assert df.recipient.str.startswith(" ").sum() == 0
    assert set(df.naics_subsector) == {"Construction of buildings", "Heavy and civil engineering", "Specialty trade contractors"}


def test_model_beats_baseline_and_never_uses_amount(tmp_path, monkeypatch):
    p = tmp_path / "raw.json"; p.write_text(json.dumps(fake_records()))
    monkeypatch.setattr(transform, "RESULTS", tmp_path); monkeypatch.setattr(model, "RESULTS", tmp_path)
    df, _ = transform.transform(p, create_engine(f"sqlite:///{tmp_path/'w.db'}"))
    assert "amount" not in model.features(df).columns
    scored, summary = model.run(df)
    assert summary["test"]["roc_auc"] > 0.7
    assert scored.predicted_high_value_probability.between(0, 1).all()
    assert (tmp_path / "high_value_model.pkl").exists()
