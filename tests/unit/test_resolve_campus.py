"""
Unit tests for UOIResearchBotV25._resolve_campus_dom_value.

This is the highest-value test module: it exercises every resolution branch
of the core algorithm that was the root cause of the campus selection bug.

Resolution order under test:
  Pass 1 — exact value match (campus_id == option value attribute)
  Pass 2 — campus_name is a substring of the option text label (case-insensitive)
  Pass 3 — option text label is a substring of campus_name (case-insensitive)
  No-match — None returned; warning logged

Key technique: mock_page.evaluate.return_value drives the options list that
_read_select_options() returns, which is then used by _resolve_campus_dom_value().
No need to patch _read_select_options separately — the real method chain is exercised.
"""

import logging
import pytest
from main import SEL_CAMPUS

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Pass 1: Exact value match
# ---------------------------------------------------------------------------

async def test_exact_match_returns_campus_id(bot, mock_page):
    """
    When the campus_id key ('IUINA') appears as a DOM option value,
    Pass 1 must return it immediately.
    Real-world case: IU Indianapolis where DOM value == API code.
    """
    mock_page.evaluate.return_value = [
        {"value": "IUINA", "text": "IU Indianapolis"},
        {"value": "IUBBLO", "text": "IU Bloomington"},
    ]
    result = await bot._resolve_campus_dom_value(mock_page, "IUINA", "Indianapolis")
    assert result == "IUINA"


async def test_exact_match_returns_value_not_text(bot, mock_page):
    """Return value must be the option VALUE attribute, never the display text."""
    mock_page.evaluate.return_value = [
        {"value": "IUINA", "text": "IU Indianapolis"},
    ]
    result = await bot._resolve_campus_dom_value(mock_page, "IUINA", "Indianapolis")
    assert result == "IUINA"
    assert result != "IU Indianapolis"


async def test_exact_match_first_option_wins(bot, mock_page):
    """When the matching option is first in the list, it must still be found."""
    mock_page.evaluate.return_value = [
        {"value": "IUSEA", "text": "IU Southeast"},
        {"value": "IUBBLO", "text": "IU Bloomington"},
    ]
    result = await bot._resolve_campus_dom_value(mock_page, "IUSEA", "Southeast")
    assert result == "IUSEA"


# ---------------------------------------------------------------------------
# Pass 2: campus_name is a substring of option text
# ---------------------------------------------------------------------------

async def test_fuzzy_pass2_name_in_label(bot, mock_page):
    """
    'Bloomington' (campus_name) contained in 'IU Bloomington Campus' (label).
    Real-world case: Bloomington campus where DOM value != IUBBLO.
    Expected: returns the actual DOM value 'BLO001', not the API code.
    """
    mock_page.evaluate.return_value = [
        {"value": "BLO001", "text": "IU Bloomington Campus"},
    ]
    result = await bot._resolve_campus_dom_value(mock_page, "IUBBLO", "Bloomington")
    assert result == "BLO001"


async def test_fuzzy_pass2_case_insensitive(bot, mock_page):
    """Case difference between campus_name and option text must not prevent match."""
    mock_page.evaluate.return_value = [
        {"value": "BLO001", "text": "IU BLOOMINGTON"},
    ]
    result = await bot._resolve_campus_dom_value(mock_page, "IUBBLO", "Bloomington")
    assert result == "BLO001"


async def test_fuzzy_pass2_returns_dom_value_not_api_code(bot, mock_page):
    """The resolved value must be what the DOM has, not the hardcoded API code."""
    mock_page.evaluate.return_value = [
        {"value": "SOUTHEAST_PORTAL", "text": "IU Southeast Campus"},
    ]
    result = await bot._resolve_campus_dom_value(mock_page, "IUSEA", "Southeast")
    assert result == "SOUTHEAST_PORTAL"
    assert result != "IUSEA"


# ---------------------------------------------------------------------------
# Pass 3: option text is a substring of campus_name
# ---------------------------------------------------------------------------

async def test_fuzzy_pass3_label_in_name(bot, mock_page):
    """
    'East' (option label) contained in 'East Indiana' (campus_name).
    This covers the reverse-substring case.
    """
    mock_page.evaluate.return_value = [
        {"value": "EAS002", "text": "East"},
    ]
    result = await bot._resolve_campus_dom_value(mock_page, "IUEAS", "East Indiana")
    assert result == "EAS002"


async def test_fuzzy_pass3_case_insensitive(bot, mock_page):
    mock_page.evaluate.return_value = [
        {"value": "EAS002", "text": "EAST"},
    ]
    result = await bot._resolve_campus_dom_value(mock_page, "IUEAS", "East Indiana")
    assert result == "EAS002"


# ---------------------------------------------------------------------------
# Pass 1 takes precedence over fuzzy
# ---------------------------------------------------------------------------

async def test_exact_match_wins_over_fuzzy(bot, mock_page):
    """
    When both exact (Pass 1) and fuzzy (Pass 2/3) would match,
    the exact match must win — it is checked first.
    """
    mock_page.evaluate.return_value = [
        {"value": "IUINA", "text": "IU Indianapolis"},
        {"value": "INDYFUZZY", "text": "Indianapolis Campus Extra"},
    ]
    result = await bot._resolve_campus_dom_value(mock_page, "IUINA", "Indianapolis")
    assert result == "IUINA"


# ---------------------------------------------------------------------------
# No match: all passes fail
# ---------------------------------------------------------------------------

async def test_no_match_returns_none(bot, mock_page):
    """
    When no option matches by value or by text, must return None.
    This triggers the 'skip campus' path in scrape().
    """
    mock_page.evaluate.return_value = [
        {"value": "PURDUE_01", "text": "Purdue University"},
        {"value": "PURDUE_02", "text": "Purdue Fort Wayne"},
    ]
    result = await bot._resolve_campus_dom_value(mock_page, "IUBBLO", "Bloomington")
    assert result is None


async def test_no_match_logs_warning(bot, mock_page, caplog):
    """A warning with 'could not resolve' must be emitted when no match is found."""
    mock_page.evaluate.return_value = [
        {"value": "UNKNOWN", "text": "Some Other University"},
    ]
    with caplog.at_level(logging.WARNING):
        await bot._resolve_campus_dom_value(mock_page, "IUBBLO", "Bloomington")
    messages = " ".join(r.message for r in caplog.records).lower()
    assert "could not resolve" in messages


# ---------------------------------------------------------------------------
# Empty dropdown: no options at all
# ---------------------------------------------------------------------------

async def test_empty_options_returns_none(bot, mock_page):
    """When the dropdown has no options (AJAX failed), must return None."""
    mock_page.evaluate.return_value = []
    result = await bot._resolve_campus_dom_value(mock_page, "IUINA", "Indianapolis")
    assert result is None


async def test_empty_options_logs_error(bot, mock_page, caplog):
    """An error-level log with 'no options' must be emitted for empty dropdown."""
    mock_page.evaluate.return_value = []
    with caplog.at_level(logging.ERROR):
        await bot._resolve_campus_dom_value(mock_page, "IUINA", "Indianapolis")
    messages = " ".join(r.message for r in caplog.records).lower()
    assert "no options" in messages


# ---------------------------------------------------------------------------
# Single-option edge cases
# ---------------------------------------------------------------------------

async def test_single_option_exact_match(bot, mock_page):
    mock_page.evaluate.return_value = [{"value": "IUSEA", "text": "IU Southeast"}]
    result = await bot._resolve_campus_dom_value(mock_page, "IUSEA", "Southeast")
    assert result == "IUSEA"


async def test_single_option_fuzzy_match(bot, mock_page):
    mock_page.evaluate.return_value = [{"value": "SEA_CAMPUS", "text": "IU Southeast"}]
    result = await bot._resolve_campus_dom_value(mock_page, "IUSEA", "Southeast")
    assert result == "SEA_CAMPUS"
