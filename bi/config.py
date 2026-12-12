"""Settings and paths for the BI pipeline."""
import logging
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
REFERENCE = ROOT / "data" / "reference"
TABLEAU = ROOT / "data" / "tableau"
RESULTS = ROOT / "results"
DB_URL = os.environ.get("DB_URL", f"sqlite:///{ROOT / 'data' / 'warehouse.db'}")
API = "https://api.usaspending.gov/api/v2/search/spending_by_award/"
FISCAL_YEAR = int(os.environ.get("FISCAL_YEAR", "2025"))        # FY2025 = Oct 2024 to Sep 2025
PAGES_PER_MONTH = int(os.environ.get("PAGES_PER_MONTH", "10"))   # 100 awards per page
SEED = 8530
FIELDS = ["Award ID", "Recipient Name", "Award Amount", "Start Date", "End Date", "Awarding Agency",
          "Awarding Sub Agency", "Contract Award Type", "NAICS", "Place of Performance State Code", "Description"]
for d in (RAW, TABLEAU, RESULTS):
    d.mkdir(parents=True, exist_ok=True)


def get_logger(name):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(RESULTS / "pipeline.log")])
    return logging.getLogger(name)
