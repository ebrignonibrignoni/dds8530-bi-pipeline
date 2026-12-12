# Business Intelligence for Federal Construction Contracts

DDS-8530 Big Data Integration, Signature Assignment 8. Author: C. Elizabeth Brignoni Brignoni.

An ETL and predictive analytics pipeline that feeds a Tableau dashboard of federal construction contract awards (NAICS sector 23) from USAspending.gov.

| Stage | Tools | Code |
| --- | --- | --- |
| Extract from an API (USAspending.gov awards), a CSV (state to Census region reference) and a SQL database | requests, pandas, SQLAlchemy | `bi/extract.py`, `bi/transform.py` |
| Stage in SQL, join with SQL, clean and transform | SQLAlchemy, SQLite, pandas | `bi/transform.py` |
| Predict whether an award is high value (at least $1M) from information known at award time | scikit-learn (GridSearchCV) | `bi/model.py` |
| Load scored awards for Tableau (CSV) and back to SQL | pandas, SQLAlchemy | `bi/load.py` |
| Schedule weekly refreshes | GitHub Actions cron; Apache Airflow DAG and crontab alternatives | `.github/workflows/refresh.yml`, `airflow/dags/`, `scripts/crontab.txt` |

The Tableau data source is `data/tableau/construction_awards_scored.csv`, refreshed every Monday by the scheduled workflow.

```bash
pip install -r requirements.txt
python -m pytest -v
python run_all.py
```
