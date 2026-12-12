"""Load: write the scored awards and model comparison for Tableau (CSV) and back to the SQL warehouse."""
import json

import pandas as pd
from sqlalchemy import create_engine

from bi.config import DB_URL, RESULTS, TABLEAU, get_logger

log = get_logger("load")
COLUMNS = ["award_id", "recipient", "agency", "sub_agency", "award_type", "naics_code", "naics_description",
           "naics_subsector", "state_code", "state_name", "census_region", "census_division", "start_date",
           "end_date", "start_month", "fiscal_year", "duration_days", "amount", "award_size_band", "high_value",
           "predicted_high_value_probability", "predicted_high_value", "risk_band", "model_split"]


def load(scored: pd.DataFrame, summary: dict, engine=None):
    engine = engine or create_engine(DB_URL)
    out = scored[COLUMNS].copy()
    for c in ("start_date", "end_date", "start_month"):
        out[c] = pd.to_datetime(out[c]).dt.strftime("%Y-%m-%d")
    out.to_csv(TABLEAU / "construction_awards_scored.csv", index=False)
    out.to_sql("awards_scored", engine, if_exists="replace", index=False)
    rows = [{"model": k, **{m: v.get(m) for m in ("cv_roc_auc", "test_roc_auc", "tuning_seconds")}}
            for k, v in summary["models"].items()]
    pd.DataFrame(rows).to_csv(TABLEAU / "model_comparison.csv", index=False)
    meta = {"rows": len(out), "columns": out.shape[1], "file": "data/tableau/construction_awards_scored.csv"}
    (RESULTS / "tableau_extract.json").write_text(json.dumps(meta, indent=2))
    log.info("Tableau extract: %s", meta)
    return meta
