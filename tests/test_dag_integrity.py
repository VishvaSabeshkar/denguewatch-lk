"""DAG integrity tests: every DAG file loads, and the whole pipeline is there."""
import inspect

import pytest

try:  # Airflow 3.4 location
    from airflow.dag_processing.dagbag import DagBag
except ImportError:  # older location
    from airflow.models.dagbag import DagBag

DAGS_DIR = "/opt/airflow/dags"
EXPECTED_DAGS = {
    "load_districts",
    "ingest_weather",
    "backfill_weather_history",
    "load_dengue_history",
    "download_wer_pdfs",
    "load_wer_dengue",
    "transform_dbt",
    "export_dashboard",
    "publish_dashboard",
}


@pytest.fixture(scope="module")
def dagbag():
    # Airflow 3.4's DagBag has no include_examples argument; older versions do
    kwargs = {"dag_folder": DAGS_DIR}
    if "include_examples" in inspect.signature(DagBag.__init__).parameters:
        kwargs["include_examples"] = False
    return DagBag(**kwargs)


def our_dag_ids(dagbag):
    """Only the DAGs loaded from our folder (ignores any Airflow example DAGs)."""
    return {dag_id for dag_id, dag in dagbag.dags.items() if dag.fileloc.startswith(DAGS_DIR)}


def test_no_import_errors(dagbag):
    assert dagbag.import_errors == {}, f"DAG import errors: {dagbag.import_errors}"


def test_all_pipeline_dags_are_present(dagbag):
    assert our_dag_ids(dagbag) == EXPECTED_DAGS


@pytest.mark.parametrize("dag_id", sorted(EXPECTED_DAGS))
def test_every_dag_is_tagged_denguewatch(dagbag, dag_id):
    assert "denguewatch" in dagbag.dags[dag_id].tags


@pytest.mark.parametrize("dag_id", sorted(EXPECTED_DAGS))
def test_every_dag_has_tasks(dagbag, dag_id):
    assert len(dagbag.dags[dag_id].tasks) > 0