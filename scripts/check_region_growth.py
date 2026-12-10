"""Per-district check: year-to-date (B) growth should equal this week's cases (A)."""
import sys
from pathlib import Path

sys.path.insert(0, "/opt/airflow/dags")
from denguewatch_lib.wer_parser import WerOutOfScope, parse_wer  # noqa: E402

weeks = []
for pdf in sorted(Path("/opt/airflow/wer_pdfs/2026").glob("wer_2026_no_*.pdf")):
    try:
        weeks.append(parse_wer(pdf))
    except WerOutOfScope:
        continue
weeks.sort(key=lambda w: w["week"])

print("week | mismatches | region: cases A / growth of B")
for prev, cur in zip(weeks, weeks[1:]):
    if cur["week"] != prev["week"] + 1:
        continue
    before = {r["region"]: r["cumulative"] for r in prev["rows"]}
    bad = [
        f"{r['region']}: {r['cases']}/{r['cumulative'] - before[r['region']]}"
        for r in cur["rows"]
        if r["cumulative"] - before[r["region"]] != r["cases"]
    ]
    print(f"W{cur['week']:02d} | {len(bad):2d} | {', '.join(bad[:8])}")
