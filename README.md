# Federal Construction Contract Intelligence

**ETL, predictive scoring and a self-refreshing Tableau dashboard for U.S. federal construction spending**

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white) ![SQL](https://img.shields.io/badge/SQL-336791?style=flat-square&logo=postgresql&logoColor=white) ![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?style=flat-square&logo=scikitlearn&logoColor=white) ![Tableau](https://img.shields.io/badge/Tableau-E97627?style=flat-square&logo=tableau&logoColor=white) ![Apache Airflow](https://img.shields.io/badge/Apache%20Airflow-017CEE?style=flat-square&logo=apacheairflow&logoColor=white) ![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-2088FF?style=flat-square&logo=githubactions&logoColor=white)

**Business question:** which federal construction awards will be high value, and where is the money going?

## At a glance

- Pulls **11,692** awards from the USAspending.gov API every week, joins them with reference data in SQL and cleans them to **11,228** analysis-ready records
- Scores every award with a tuned random forest: **0.943 ROC AUC** and **0.913 accuracy**, against a 0.500 baseline
- Refreshes the Tableau data source automatically every Monday through a scheduled GitHub Actions workflow, with Airflow and cron alternatives
- Full refresh in about **3 minutes**, covered by automated tests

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

## Results (latest scheduled run, see results/last_run.json)

| Measure | Result |
| --- | --- |
| Awards extracted / after cleaning | 11,692 / 11,228 (234 duplicates and 230 zero or negative amounts removed; 1,334 missing states labeled Unknown) |
| Training / test rows | 8,421 / 2,807 (12.7% high-value awards) |
| Test ROC AUC: majority baseline / logistic regression / random forest / gradient boosting | 0.500 / 0.930 / 0.943 / 0.944 |
| Selected model | Random forest, decision threshold 0.70 |
| Test accuracy and F1 at the 0.70 threshold | 0.913 and 0.689 (vs. 0.861 and 0.628 at the default 0.50) |
| Confusion matrix (test) | 2,291 true negatives, 161 false positives, 84 false negatives, 271 true positives |
| Full refresh run time | 189.7 s (API extract 171.3 s) |

The random forest had the best cross-validated ROC AUC (0.940). The 0.70 decision threshold was tuned to maximize F1 on out-of-fold training predictions, never on the test split.

## Academic context

Built by C. Elizabeth Brignoni Brignoni as part of doctoral coursework (DDS-8530 Big Data Integration, National University, PhD in Technology Management, Data Science Specialization).

## About the author

C. Elizabeth Brignoni Brignoni, PhD student in Technology Management (Data Science Specialization) at National University and construction project manager with 12+ years in federal and commercial work. Portfolio: [c-elizabeth-brignoni.netlify.app](https://c-elizabeth-brignoni.netlify.app) | [LinkedIn](https://www.linkedin.com/in/c-brignoni-brignoni-47a58b246)
