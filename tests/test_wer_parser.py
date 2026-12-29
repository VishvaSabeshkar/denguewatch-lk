"""Unit tests for the WER PDF parser (the most fragile part of the pipeline)."""
import contextlib
from datetime import date
from pathlib import Path

import pytest

from denguewatch_lib import wer_parser as wp
from denguewatch_lib.wer_parser import (
    RDHS_REGIONS, WerOutOfScope, WerParseError, _match_row, _resolve_name,
    find_copy_weeks, is_copy_of, parse_week, parse_wer,
)

PDF_DIR = Path("/opt/airflow/wer_pdfs/2026")


def page_text(vol_no="Vol. 53 No. 40", title="21st – 27th Sep 2026 (39th Week)"):
    """A minimal page text with the parts parse_week reads."""
    return f"WER Sri Lanka - {vol_no}\nTable 1: Distribution of Notified Diseases by MOH {title}\n"


# --- parse_week: which Monday-Sunday week does the table cover? -----------------

def test_normal_week():
    year, week, start, end, report_no, warnings = parse_week(page_text())
    assert (year, week, report_no) == (2026, 39, 40)
    assert (start, end) == (date(2026, 9, 21), date(2026, 9, 27))
    assert warnings == []


def test_title_year_typo_is_a_warning_not_an_error():
    # Real case: reports No 02/03 typed 2025 instead of 2026
    text = page_text("Vol. 53 No. 02", "29th Dec – 04th Jan 2025 (1st Week)")
    year, week, start, end, report_no, warnings = parse_week(text)
    assert (year, week) == (2026, 1)
    assert (start, end) == (date(2025, 12, 29), date(2026, 1, 4))
    assert len(warnings) == 1 and "year typo" in warnings[0]


def test_first_report_covering_last_year_is_out_of_scope():
    # Real case: report No 01 covered 2025's last (Sat-Fri) week
    text = page_text("Vol. 53 No. 01", "20th – 26th Dec 2025 (52nd Week)")
    with pytest.raises(WerOutOfScope):
        parse_week(text)


@pytest.mark.parametrize(
    "vol_no, title, expected",
    [
        # the first 2027 reports cover the last weeks of 2026 (2026 has 53 ISO weeks)
        ("Vol. 54 No. 01", "21st – 27th Dec 2026 (52nd Week)",
         (2026, 52, date(2026, 12, 21))),
        ("Vol. 54 No. 02", "28th Dec – 03rd Jan 2027 (53rd Week)",
         (2026, 53, date(2026, 12, 28))),
        ("Vol. 54 No. 03", "04th – 10th Jan 2027 (1st Week)",
         (2027, 1, date(2027, 1, 4))),
    ],
)
def test_reports_around_new_year_2027(vol_no, title, expected):
    year, week, start, _, _, warnings = parse_week(page_text(vol_no, title))
    assert (year, week, start) == expected
    assert warnings == []


def test_title_date_that_disagrees_with_the_week_fails():
    with pytest.raises(WerParseError, match="Title says"):
        parse_week(page_text(title="20th – 26th Sep 2026 (39th Week)"))


def test_missing_week_number_fails():
    with pytest.raises(WerParseError, match="Could not read"):
        parse_week(page_text(title="21st – 27th Sep 2026"))


def test_impossible_week_number_fails():
    with pytest.raises(WerParseError, match="not a real ISO week"):
        parse_week(page_text(title="21st – 27th Sep 2026 (54th Week)"))


# --- _resolve_name: region names, typos and truncation -------------------------

@pytest.mark.parametrize(
    "key, expected",
    [
        ("colombo", "Colombo"),
        ("nuwaraeliya", "Nuwara Eliya"),     # two words, spaces removed
        ("srilanka", "SRI LANKA"),            # the total row
        ("puttlam", "Puttalam"),              # known source typo
        ("anuradhapur", "Anuradhapura"),      # truncated, but clearly unique
        ("kalmunai", "Kalmunai"),
        # too short: could be Matale or Matara
        ("matar", None),
        ("xyz", None),
    ],
)
def test_resolve_name(key, expected):
    assert _resolve_name(key) == expected


# --- _match_row: '<name> <numbers...>' ------------------------------------------

def zeros(n=20):
    return ["0"] * n


def test_row_with_name_and_numbers():
    assert _match_row(["Colombo", "11", "19604", *zeros()]
                      ) == ("Colombo", 11, 19604)


def test_row_with_junk_before_the_name():
    assert _match_row(["P", "Galle", "217", "5000", *zeros()]
                      ) == ("Galle", 217, 5000)


def test_two_word_name():
    assert _match_row(["Nuwara", "Eliya", "3", "250", *
                      zeros()]) == ("Nuwara Eliya", 3, 250)


def test_too_few_numbers_is_not_a_row():
    assert _match_row(["Colombo", "11", "19604", "0", "0"]) is None


def test_dengue_columns_must_be_whole_numbers():
    assert _match_row(["Colombo", "94.4", "19604", *zeros()]) is None


# --- is_copy_of: the copy-paste detector -----------------------------------------

def week(cases):
    return {"rows": [{"region": f"R{i}", "cases": c} for i, c in enumerate(cases)]}


def test_identical_week_is_a_copy():
    assert is_copy_of(week([5, 9, 12]), week([5, 9, 12])) is True


def test_different_week_is_not_a_copy():
    assert is_copy_of(week([5, 9, 12]), week([5, 9, 13])) is False


def test_all_zero_weeks_are_not_called_a_copy():
    assert is_copy_of(week([0, 0, 0]), week([0, 0, 0])) is False


# --- find_copy_weeks: which weeks are left out -----------------------------------

def dated_week(year, week_no, cases):
    return week(cases) | {
        "year": year, "week": week_no, "week_start": date.fromisocalendar(year, week_no, 1),
    }


def test_copy_inside_a_year_is_found():
    weeks = [dated_week(2026, 25, [5, 9]), dated_week(2026, 26, [5, 9]),
             dated_week(2026, 27, [6, 9])]
    assert find_copy_weeks(weeks) == {(2026, 26)}


def test_copy_across_new_year_is_found():
    weeks = [dated_week(2026, 53, [5, 9]), dated_week(2027, 1, [5, 9])]
    assert find_copy_weeks(weeks) == {(2027, 1)}


def test_same_numbers_after_a_gap_are_not_a_copy():
    weeks = [dated_week(2026, 25, [5, 9]), dated_week(2026, 27, [5, 9])]
    assert find_copy_weeks(weeks) == set()


# --- parse_wer: full validation, with the PDF reader replaced by fake lines ------

def table_lines(cases=None, total_extra=0, drop=None, duplicate=None):
    """Build fake table lines: one per region + the SRI LANKA total."""
    cases = cases or {name: i + 1 for i, name in enumerate(RDHS_REGIONS)}
    lines = []
    for name in RDHS_REGIONS:
        if name == drop:
            continue
        lines.append(
            f"{name} {cases[name]} {cases[name] * 10} " + " ".join(zeros()))
    if duplicate:
        lines.append(f"{duplicate} 1 10 " + " ".join(zeros()))
    total = sum(cases.values()) + total_extra
    lines.append(
        f"SRI LANKA {total} {sum(cases.values()) * 10} " + " ".join(zeros()))
    return lines


@pytest.fixture
def fake_pdf(monkeypatch):
    """Replace the PDF reading with our own text and lines."""
    def use(lines, text=None):
        monkeypatch.setattr(wp.pdfplumber, "open",
                            lambda path: contextlib.nullcontext(None))
        monkeypatch.setattr(wp, "_find_table_page",
                            lambda pdf: (None, text or page_text()))
        monkeypatch.setattr(wp, "_rotated_lines", lambda page: lines)
    return use


def test_valid_table_is_parsed(fake_pdf):
    fake_pdf(table_lines())
    result = parse_wer("fake.pdf")
    assert result["week_start"] == date(2026, 9, 21)
    assert len(result["rows"]) == 26
    assert result["total_cases"] == sum(range(1, 27))
    assert {"region": "Kalmunai", "cases": 26,
            "cumulative": 260} in result["rows"]


def test_regions_that_dont_add_up_fail(fake_pdf):
    fake_pdf(table_lines(total_extra=1))
    with pytest.raises(WerParseError, match="don't add up"):
        parse_wer("fake.pdf")


def test_missing_region_fails(fake_pdf):
    fake_pdf(table_lines(drop="Mannar"))
    with pytest.raises(WerParseError, match="Missing rows"):
        parse_wer("fake.pdf")


def test_region_appearing_twice_fails(fake_pdf):
    fake_pdf(table_lines(duplicate="Colombo"))
    with pytest.raises(WerParseError, match="appears twice"):
        parse_wer("fake.pdf")


# --- Regression tests on the real PDFs (skipped where the PDFs aren't available) -

def real_pdf(no):
    path = PDF_DIR / f"wer_2026_no_{no:02d}.pdf"
    if not path.exists():
        pytest.skip(f"{path.name} not available (PDFs are not in Git)")
    return path


def test_real_report_40_known_values():
    result = parse_wer(real_pdf(40))
    cases = {r["region"]: r["cases"] for r in result["rows"]}
    assert result["week_start"] == date(2026, 9, 21)
    assert (cases["Colombo"], cases["Matale"],
            cases["Mannar"]) == (11, 230, 167)


def test_real_report_27_is_detected_as_a_copy_of_26():
    assert is_copy_of(parse_wer(real_pdf(26)), parse_wer(real_pdf(27))) is True


def test_real_report_01_is_out_of_scope():
    with pytest.raises(WerOutOfScope):
        parse_wer(real_pdf(1))