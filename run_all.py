"""ETL and model refresh: extract (API) -> stage and join (SQL, CSV) -> clean (pandas) -> model -> load for Tableau."""
import json
import sys
import time

from bi import extract, load, model, transform
from bi.config import RESULTS, get_logger

log = get_logger("run_all")


def main(skip_extract=False):
    t0, times = time.perf_counter(), {}
    def step(name, fn):
        t = time.perf_counter(); out = fn(); times[name] = round(time.perf_counter() - t, 2); return out
    if not skip_extract:
        step("extract", extract.extract)
    df, rep = step("transform", transform.transform)
    scored, summary = step("model", lambda: model.run(df))
    meta = step("load", lambda: load.load(scored, summary))
    times["total"] = round(time.perf_counter() - t0, 2)
    run = {"finished_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()), "cleaning": rep,
           "tableau_extract": meta, "step_seconds": times, "selected_model": summary["selected_model"],
           "test": summary["test"]}
    (RESULTS / "last_run.json").write_text(json.dumps(run, indent=2, default=str))
    log.info("Run complete: %s", json.dumps(run, default=str))


if __name__ == "__main__":
    main(skip_extract="--skip-extract" in sys.argv)
