"""
Unit tests for module-level constants in main.py.

These tests act as regression guards: if a campus is accidentally removed,
a selector typo is introduced, or a term code is changed, these tests will
fail immediately rather than letting a silent bug propagate to production.
"""

import pytest
from main import CAMPUS_MAP, TERM_MAP, SEL_CAMPUS, SEL_TERM, TERM_WAIT_MS

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# CAMPUS_MAP
# ---------------------------------------------------------------------------

def test_campus_map_has_nine_entries():
    """CAMPUS_MAP must contain exactly 9 IU campuses."""
    assert len(CAMPUS_MAP) == 9


def test_campus_map_contains_all_expected_keys():
    expected = {"IUBBLO", "IUCOL", "IUEAS", "IUFTW", "IUINA",
                "IUKOK", "IUNOR", "IUSBH", "IUSEA"}
    assert set(CAMPUS_MAP.keys()) == expected


def test_campus_map_all_values_are_nonempty_strings():
    for code, name in CAMPUS_MAP.items():
        assert isinstance(name, str) and name.strip() != "", (
            f"Campus code '{code}' has an empty or invalid display name."
        )


def test_campus_map_all_keys_are_nonempty_strings():
    for code in CAMPUS_MAP:
        assert isinstance(code, str) and code.strip() != "", (
            "Found a campus code that is empty or not a string."
        )


# ---------------------------------------------------------------------------
# TERM_MAP
# ---------------------------------------------------------------------------

def test_term_map_has_five_entries():
    """TERM_MAP must contain exactly 5 academic terms."""
    assert len(TERM_MAP) == 5


def test_term_map_keys_are_digit_strings():
    """Term codes must be numeric strings (e.g. '4262'), not integers."""
    for code in TERM_MAP:
        assert code.isdigit(), f"Non-numeric term code found: {code!r}"


def test_term_map_all_values_are_nonempty_strings():
    for code, name in TERM_MAP.items():
        assert isinstance(name, str) and name.strip() != "", (
            f"Term code '{code}' has an empty or invalid display name."
        )


def test_term_map_contains_spring_2026():
    """Spring 2026 is the primary test term referenced throughout the suite."""
    assert "4262" in TERM_MAP
    assert TERM_MAP["4262"] == "Spring 2026"


def test_term_map_contains_fall_2025():
    assert "4258" in TERM_MAP
    assert TERM_MAP["4258"] == "Fall 2025"


# ---------------------------------------------------------------------------
# CSS Selectors
# ---------------------------------------------------------------------------

def test_sel_campus_targets_correct_element():
    assert SEL_CAMPUS == "select#cs-campus-search__select"


def test_sel_term_targets_correct_element():
    assert SEL_TERM == "select#cs-term-search__select"


# ---------------------------------------------------------------------------
# Timeout constant
# ---------------------------------------------------------------------------

def test_term_wait_ms_is_45_seconds():
    """Timeout raised to 45s after Southeast screenshot showed spinner at 20s."""
    assert TERM_WAIT_MS == 45_000
