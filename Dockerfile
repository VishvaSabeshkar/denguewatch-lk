FROM apache/airflow:3.4.0

# dbt in its own virtualenv → no library conflicts with Airflow
RUN python -m venv /home/airflow/dbt_venv \
 && /home/airflow/dbt_venv/bin/pip install --no-cache-dir "dbt-core==1.11.*" dbt-postgres \
 && ln -s /home/airflow/dbt_venv/bin/dbt /home/airflow/.local/bin/dbt

# PDF text extraction for the Weekly Epidemiological Reports
RUN pip install --no-cache-dir pdfplumber

# Testing tools (unit tests run inside this container)
RUN pip install --no-cache-dir pytest