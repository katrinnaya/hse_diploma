from datetime import datetime

from airflow import DAG
from airflow.operators.python import PythonOperator

from etl.load_to_stage import load_stage
from etl.validate_and_clean_stage import run_validate_and_clean
from etl.transform_to_curated import transform_to_curated

default_args = {"owner": "diploma", "retries": 0}

with DAG(
    dag_id="wish_etl_pipeline",
    description="Обработка данных: ETL-пайплайн Raw -> Stage -> Curated",
    start_date=datetime(2026, 1, 1),
    schedule_interval=None,
    catchup=False,
    default_args=default_args,
    tags=["diploma", "etl"],
) as dag:
    task_load_stage = PythonOperator(
        task_id="load_stage",
        python_callable=load_stage,
    )

    task_validate_stage = PythonOperator(
        task_id="validate_stage",
        python_callable=run_validate_and_clean,
    )

    task_transform_to_curated = PythonOperator(
        task_id="transform_to_curated",
        python_callable=transform_to_curated,
    )

    task_load_stage >> task_validate_stage >> task_transform_to_curated
