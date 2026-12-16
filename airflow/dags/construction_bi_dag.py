"""
Apache Airflow version of the same schedule (an alternative to the GitHub Actions cron job).
Place this file in the Airflow dags/ folder with the repository on the worker's PYTHONPATH.
Each task is one pipeline stage, so a failure can be retried without rerunning earlier stages.
"""
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator


def _extract():
    from bi import extract
    extract.extract()


def _transform_model_load():
    from bi import load, model, transform
    df, _ = transform.transform()
    scored, summary = model.run(df)
    load.load(scored, summary)


with DAG(
    dag_id="construction_bi_refresh",
    schedule="17 13 * * 1",            # same weekly cron expression as the GitHub Actions workflow
    start_date=datetime(2026, 12, 1),
    catchup=False,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=10)},
    tags=["construction-bi", "tableau"],
) as dag:
    extract_task = PythonOperator(task_id="extract_usaspending", python_callable=_extract)
    refresh_task = PythonOperator(task_id="transform_model_load", python_callable=_transform_model_load)
    extract_task >> refresh_task
