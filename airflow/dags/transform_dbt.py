import pendulum
from airflow.sdk import dag
from airflow.providers.standard.operators.bash import BashOperator

from denguewatch_lib.assets import MARTS_RISK, RAW_DENGUE, RAW_WEATHER


@dag(
    dag_id="transform_dbt",
    schedule=(RAW_WEATHER | RAW_DENGUE),  # run when EITHER asset is updated
    start_date=pendulum.datetime(2026, 11, 1, tz="Asia/Colombo"),
    catchup=False,
    max_active_runs=1,  # never two dbt runs at the same time
    tags=["denguewatch", "transform", "dbt"],
)
def transform_dbt():

    BashOperator(
        task_id="dbt_build",
        bash_command="dbt build --exclude tag:analysis",  # skip the slow analysis models
        cwd="/opt/airflow/dbt",
        outlets=[MARTS_RISK],  # "the final risk table is fresh" → triggers Step 17
        retries=1,
    )


transform_dbt()