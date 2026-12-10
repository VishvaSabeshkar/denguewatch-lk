"""Run the WER parser on every downloaded 2026 PDF and print a health report."""
import sys
from pathlib import Path

sys.path.insert(0, "/opt/airflow/dags")
from denguewatch_lib.wer_parser import WerOutOfScope, is_copy_of, parse_wer  # noqa: E402

pdfs = sorted(Path("/opt/airflow/wer_pdfs/2026").glob("wer_2026_no_*.pdf"))
results = []
for pdf in pdfs:
    try:
        r = parse_wer(pdf)
    except WerOutOfScope as err:  # fine, just not a week we load from WER
        print(f"SKIP {pdf.name}: {err}")
        continue
    except Exception as err:  # report every failure, keep going
        print(f"FAIL {pdf.name}: {type(err).__name__}: {err}")
        continue
    results.append(r)
    print(
        f"OK   {pdf.name}: {r['year']}-W{r['week']:02d} "
        f"{r['week_start']} -> {r['week_end']} | {len(r['rows'])} regions | "
        f"cases {r['total_cases']:>5} | year-to-date {r['total_cumulative']:>6}"
    )
    for warning in r["warnings"]:
        print(f"     WARN {warning}")

print(f"\nParsed {len(results)}/{len(pdfs)} reports")

# Check 1: no missing or duplicate weeks
weeks = sorted((r["year"], r["week"]) for r in results)
dupes = {w for w in weeks if weeks.count(w) > 1}
print(f"Weeks covered: {weeks[0]} to {weeks[-1]}  duplicates: {sorted(dupes) or 'none'}")

# Check 2: year-to-date should grow by about this week's cases
print("\nYear-to-date growth vs reported cases (WARN = differs by >10%):")
results.sort(key=lambda r: (r["year"], r["week"]))
for prev, cur in zip(results, results[1:]):
    if cur["year"] != prev["year"]:
        continue
    growth = cur["total_cumulative"] - prev["total_cumulative"]
    flag = "WARN" if abs(growth - cur["total_cases"]) > max(20, 0.1 * cur["total_cases"]) else "ok  "
    print(f"  {flag} W{cur['week']:02d}: cases {cur['total_cases']:>5}  growth {growth:>5}")

# Check 3: a week that is an exact copy of the week before (source copy-paste error)
print("\nCopy-paste check (all 26 regions identical to the previous week):")
copies = [
    cur for prev, cur in zip(results, results[1:])
    if cur["year"] == prev["year"] and cur["week"] == prev["week"] + 1 and is_copy_of(prev, cur)
]
for cur in copies:
    print(f"  COPY {cur['year']}-W{cur['week']:02d} (report No {cur['report_no']:02d}) - will NOT be loaded")
if not copies:
    print("  none")