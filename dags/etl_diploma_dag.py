from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

from etl.load_to_stage import load_stage
from etl.validate_and_clean_stage import run_validate_and_clean
from etl.transform_to_curated import transform_to_curated

default_args = {
    "owner": "diploma",
    "retries": 2, # при сбое повторить 2 раза
    "retry_delay": timedelta(minutes=5), # между попытками пауза 5 мин
    # для email-алертов
    "email": "user@example.com", 
    "email_on_failure": True, # при провале задачи
    "email_on_retry": True,   # при повторной попытке
    "email_on_success": False,          
}

with DAG(
    dag_id="wish_etl_pipeline",
    description="Обработка данных: ETL-пайплайн Raw → Stage → Stage Clean → Curated",
    start_date=datetime(2026, 1, 1),
    schedule_interval='0 2 * * *', # запуск ежедневно в 02:00 для минимизации нагрузки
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

