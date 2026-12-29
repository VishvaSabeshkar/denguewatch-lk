"""Shared pytest setup: make the DAG folder importable, like Airflow does."""
import sys

DAGS_DIR = "/opt/airflow/dags"
if DAGS_DIR not in sys.path:
    sys.path.insert(0, DAGS_DIR)