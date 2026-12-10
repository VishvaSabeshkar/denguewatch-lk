FROM apache/airflow:3.4.0

# dbt in its own virtualenv → no library conflicts with Airflow
RUN python -m venv /home/airflow/dbt_venv \
 && /home/airflow/dbt_venv/bin/pip install --no-cache-dir "dbt-core==1.11.*" dbt-postgres \
 && ln -s /home/airflow/dbt_venv/bin/dbt /home/airflow/.local/bin/dbt
 RUN pip install --no-cache-dir pdfplumber