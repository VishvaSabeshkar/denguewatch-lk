"""Unit tests for the historical CSV number parser."""
import pytest

from load_dengue_history import to_int


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("71", 71),
        ("71.0", 71),       # R stores numbers as decimals
        (" 5 ", 5),
        ("0", 0),
        ("", None),         # empty cell
        ("NA", None),       # R's missing value
        ("nan", None),
        (None, None),
    ],
)
def test_to_int(raw, expected):
    assert to_int(raw) == expected