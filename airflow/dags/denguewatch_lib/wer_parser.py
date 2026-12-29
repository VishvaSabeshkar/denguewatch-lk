"""
Parse Table 1 ("Distribution of Notified Diseases") of the Sri Lanka
Weekly Epidemiological Report (WER) PDF.

The table is printed sideways, so normal text extraction scrambles it.
We rebuild each table row by grouping letters that share the same x
position and reading them bottom -> top.
"""
import re
from datetime import date, datetime, timedelta

import pdfplumber

TITLE_MARKER = "Distribution of Notified Diseases"
FIRST_WER_YEAR = 2026  # weeks before this year come from the historical dataset
MIN_NUMBERS = 20  # a real table row has ~30 numbers; tolerate a few empty cells
_NUMBER = re.compile(r"^\d+(\.\d+)?$")  # 12 or 94.4

RDHS_REGIONS = [
    "Colombo", "Gampaha", "Kalutara", "Kandy", "Matale", "Nuwara Eliya",
    "Galle", "Hambantota", "Matara", "Jaffna", "Kilinochchi", "Mannar",
    "Vavuniya", "Mullaitivu", "Batticaloa", "Ampara", "Trincomalee",
    "Kurunegala", "Puttalam", "Anuradhapura", "Polonnaruwa", "Badulla",
    "Monaragala", "Ratnapura", "Kegalle", "Kalmunai",
]
TOTAL_ROW = "SRI LANKA"
# Misspellings found in real reports (source typos) -> correct name
KNOWN_TYPOS = {
    "puttlam": "Puttalam",  # report No 08, 2026
}
# "Nuwara Eliya" -> "nuwaraeliya", "SRILANKA" -> "srilanka": ignore spaces and case
_LOOKUP = {name.replace(" ", "").lower(): name for name in RDHS_REGIONS + [TOTAL_ROW]}
_LOOKUP.update(KNOWN_TYPOS)


class WerParseError(ValueError):
    """The PDF did not look the way we expect: fail loudly, never guess."""


class WerOutOfScope(WerParseError):
    """The report is fine but covers a week we take from another source."""


def _find_table_page(pdf):
    for page in pdf.pages:
        text = page.extract_text() or ""
        if TITLE_MARKER in text:
            return page, text
    raise WerParseError("Notified Diseases table not found")


def parse_week(page_text):
    """
    Work out which Monday-Sunday week Table 1 covers.
    Trust order: week number in the title > year from the volume > typed title date.
    Returns (year, week, week_start, week_end, report_no, warnings).
    """
    vol = re.search(r"Vol\.?\s*(\d+)\s*No\s*\.?\s*(\d+)", page_text)
    start = page_text.find(TITLE_MARKER)
    title = page_text[start:start + 300]
    week_match = re.search(r"\((\d{1,2})\s*(?:st|nd|rd|th)?\s*Week\)", title)
    if not vol or not week_match:
        raise WerParseError(f"Could not read volume/week. Title: {title[:150]!r}")

    report_year = 1973 + int(vol.group(1))          # Vol 53 = 2026
    report_no = int(vol.group(2))
    week = int(week_match.group(1))
    # The first reports of a year cover the last week of the previous year
    year = report_year - 1 if (week >= 50 and report_no <= 3) else report_year
    if year < FIRST_WER_YEAR:
        raise WerOutOfScope(
            f"covers {year}-W{week:02d} (previous year, older Sat-Fri weeks); "
            f"{year} comes from the historical dataset"
        )
    try:
        week_start = date.fromisocalendar(year, week, 1)
    except ValueError as err:
        raise WerParseError(f"{year}-W{week} is not a real ISO week") from err
    week_end = week_start + timedelta(days=6)

    # Double-check against the date typed in the title
    end = re.search(
        r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3})[A-Za-z]*\.?,?\s+(\d{4})\s*\(", title
    )
    if not end:
        raise WerParseError(f"No end date in title: {title[:150]!r}")
    day, month, typed_year = end.groups()
    title_end = datetime.strptime(f"{day} {month.title()} {typed_year}", "%d %b %Y").date()

    warnings = []
    if title_end != week_end:
        if (title_end.day, title_end.month) == (week_end.day, week_end.month):
            warnings.append(f"title year typo: says {title_end}, real week end is {week_end}")
        else:
            raise WerParseError(
                f"Title says the week ends {title_end} ({title_end:%A}), but "
                f"{year}-W{week:02d} (Mon-Sun) ends {week_end}. Title: {title[:120]!r}"
            )
    return year, week, week_start, week_end, report_no, warnings


def _rotated_lines(page, tolerance=1.5):
    """Rebuild the sideways table: same x = same row, read letters bottom -> top."""
    columns = []
    for ch in sorted(page.chars, key=lambda c: c["x0"]):
        if columns and abs(ch["x0"] - columns[-1][-1]["x0"]) <= tolerance:
            columns[-1].append(ch)
        else:
            columns.append([ch])

    lines = []
    for col in columns:
        col = sorted(col, key=lambda c: -c["bottom"])
        text = col[0]["text"]
        for prev, cur in zip(col, col[1:]):
            gap = prev["top"] - cur["bottom"]
            text += (" " if gap > 1.0 else "") + cur["text"]
        lines.append(text)
    return lines


def _resolve_name(key):
    """Exact match, or a clearly unique start of a name ('anuradhapur' -> Anuradhapura)."""
    if key in _LOOKUP:
        return _LOOKUP[key]
    if len(key) >= 7:
        hits = {name for full, name in _LOOKUP.items() if full.startswith(key)}
        if len(hits) == 1:
            return hits.pop()
    return None


def _match_row(tokens):
    """Find '<region name> <numbers...>' in a line, allowing junk before the name."""
    for i in range(min(3, len(tokens))):          # skip up to 2 junk tokens (e.g. 'P')
        for j in (1, 2, 3):                        # names can be 1-3 words
            name = _resolve_name("".join(tokens[i:i + j]).lower())
            if not name:
                continue
            numbers = []
            for token in tokens[i + j:]:
                if not _NUMBER.match(token):
                    break
                numbers.append(token)
            # Dengue A and B (first two) must be whole numbers
            if len(numbers) >= MIN_NUMBERS and numbers[0].isdigit() and numbers[1].isdigit():
                return name, int(numbers[0]), int(numbers[1])
    return None


def _lines_mentioning(lines, name):
    """For error messages: the raw lines that look like they belong to this region."""
    key = name.replace(" ", "").lower()[:6]
    return [line[:160] for line in lines if key in line.replace(" ", "").lower()]


def parse_wer(path):
    """Return the week and Dengue cases per RDHS region, fully validated."""
    with pdfplumber.open(path) as pdf:
        page, text = _find_table_page(pdf)
        year, week, week_start, week_end, report_no, warnings = parse_week(text)
        lines = _rotated_lines(page)

    rows = {}
    for line in lines:
        match = _match_row(line.split())
        if match:
            name, cases, cumulative = match
            if name in rows:
                raise WerParseError(f"{name} appears twice")
            rows[name] = (cases, cumulative)

    missing = [name for name in RDHS_REGIONS + [TOTAL_ROW] if name not in rows]
    if missing:
        details = "".join(
            f"\n      {name}: {_lines_mentioning(lines, name) or 'no line found'}"
            for name in missing
        )
        raise WerParseError(f"Missing rows: {missing}{details}")

    total_cases, total_cumulative = rows.pop(TOTAL_ROW)
    sum_cases = sum(cases for cases, _ in rows.values())
    sum_cumulative = sum(cum for _, cum in rows.values())
    if sum_cases != total_cases or sum_cumulative != total_cumulative:
        raise WerParseError(
            f"Regions don't add up: cases {sum_cases} vs total {total_cases}, "
            f"year-to-date {sum_cumulative} vs total {total_cumulative}"
        )

    return {
        "report_no": report_no,
        "year": year,
        "week": week,
        "week_start": week_start,
        "week_end": week_end,
        "total_cases": total_cases,
        "total_cumulative": total_cumulative,
        "warnings": warnings,
        "rows": [
            {"region": name, "cases": cases, "cumulative": cum}
            for name, (cases, cum) in rows.items()
        ],
    }


def is_copy_of(previous, current):
    """True if every region's cases equal the previous week's: a copy-paste error in the source."""
    prev = {r["region"]: r["cases"] for r in previous["rows"]}
    cur = {r["region"]: r["cases"] for r in current["rows"]}
    return prev == cur and sum(cur.values()) > 0


def find_copy_weeks(weeks):
    """
    (year, week) of every week that only repeats the week right before it.
    Compares dates, so the last week of a year and week 1 of the next year are checked too.
    """
    ordered = sorted(weeks, key=lambda w: w["week_start"])
    return {
        (cur["year"], cur["week"])
        for prev, cur in zip(ordered, ordered[1:])
        if cur["week_start"] - prev["week_start"] == timedelta(days=7) and is_copy_of(prev, cur)
    }