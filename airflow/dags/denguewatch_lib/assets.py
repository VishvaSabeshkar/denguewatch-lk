from airflow.sdk import Asset

RAW_WEATHER = Asset("raw_weather_daily")         # ingest_weather, backfill_weather_history
RAW_DENGUE = Asset("raw_dengue_weekly")          # load_dengue_history (+ PDF extraction later)
WER_PDFS = Asset("wer_pdfs")                     # download_wer_pdfs
MARTS_RISK = Asset("marts_district_week_risk")   # transform_dbt → dashboard export (Step 17)
DASHBOARD_JSON = Asset("dashboard_json")         # export_dashboard → alerts (Step 19)