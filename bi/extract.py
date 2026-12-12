"""
Extract: federal construction contract awards from the USAspending.gov API (NAICS sector 23,
contract types A to D) signed in each month of the fiscal year, with retries and paging. Filtering
on the date signed places each award in exactly one month; inside each month awards are ordered by
start date, so the sample is not ordered by amount or by agency office code.
Raw pages are saved as JSON so every run can be audited and replayed.
"""
import json
import time
from datetime import date

import requests

from bi.config import API, FIELDS, FISCAL_YEAR, PAGES_PER_MONTH, RAW, get_logger

log = get_logger("extract")


def months(fy):
    for i in range(12):
        y, m = (fy - 1, 10 + i) if i < 3 else (fy, i - 2)
        start = date(y, m, 1)
        end = date(y + (m == 12), m % 12 + 1, 1)
        yield start.isoformat(), date.fromordinal(end.toordinal() - 1).isoformat()


def post(body, tries=4):
    for k in range(tries):
        try:
            r = requests.post(API, json=body, timeout=60)
            if r.status_code == 200:
                return r.json()
            log.warning("HTTP %s: %s", r.status_code, r.text[:200])
        except requests.RequestException as e:
            log.warning("request failed: %s", e)
        time.sleep(2 ** k)
    raise RuntimeError("USAspending API did not respond after retries")


def extract(fy=FISCAL_YEAR, pages=PAGES_PER_MONTH):
    records = []
    for start, end in months(fy):
        for page in range(1, pages + 1):
            body = {"filters": {"award_type_codes": ["A", "B", "C", "D"],
                                "time_period": [{"start_date": start, "end_date": end, "date_type": "date_signed"}],
                                "naics_codes": {"require": ["23"]}},
                    "fields": FIELDS, "page": page, "limit": 100, "sort": "Start Date", "order": "asc",
                    "subawards": False}
            data = post(body)
            for r in data.get("results", []):
                r["_window_start"] = start
            records += data.get("results", [])
            if not data.get("page_metadata", {}).get("hasNext"):
                break
        log.info("%s: %d records so far", start[:7], len(records))
    path = RAW / f"usaspending_construction_fy{fy}.json"
    path.write_text(json.dumps(records))
    log.info("Extracted %d award records to %s", len(records), path.name)
    return path


if __name__ == "__main__":
    extract()
