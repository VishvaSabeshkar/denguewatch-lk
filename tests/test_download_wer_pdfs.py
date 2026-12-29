"""Unit tests for choosing which weekly reports to download."""
from datetime import date

import pytest

from download_wer_pdfs import match_reports, years_to_check


def link(vol, no, language="english"):
    return f'<a href="/storage/post/pdfs/abc123_Vol_{vol}_no_{no:02d}-{language}.pdf">Report</a>'


@pytest.mark.parametrize(
    "requested, today, expected",
    [
        # 2025 comes from the historical dataset
        (None, date(2026, 12, 29), [2026]),
        # New Year: late 2026 reports still matter
        (None, date(2027, 1, 1), [2026, 2027]),
        (None, date(2027, 6, 1), [2026, 2027]),    # also after a long outage
        (None, date(2028, 1, 5), [2027, 2028]),
        # a year typed in the trigger form wins
        (2026, date(2027, 1, 1), [2026]),
    ],
)
def test_years_to_check(requested, today, expected):
    assert years_to_check(requested, today) == expected


def test_reports_of_both_years_are_found_oldest_first():
    html = link(54, 1) + link(53, 52) + link(53, 41)
    found = [(r["year"], r["volume"], r["number"])
             for r in match_reports(html, [2026, 2027])]
    assert found == [(2026, 53, 41), (2026, 53, 52), (2027, 54, 1)]


def test_new_year_page_with_only_old_reports_is_fine():
    found = match_reports(link(53, 52), [2026, 2027])
    assert [(r["year"], r["number"]) for r in found] == [(2026, 52)]


def test_other_languages_and_years_are_ignored():
    html = link(53, 41, "sinhala") + link(53, 41, "tamil") + \
        link(52, 41) + link(53, 40)
    assert [(r["year"], r["number"])
            for r in match_reports(html, [2026])] == [(2026, 40)]


def test_first_link_wins_and_becomes_a_full_address():
    html = link(53, 41) + link(53, 41).replace("abc123", "second")
    reports = match_reports(html, [2026])
    assert len(reports) == 1
    assert reports[0]["url"] == (
        "https://www.epid.gov.lk/storage/post/pdfs/abc123_Vol_53_no_41-english.pdf")
