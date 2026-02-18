"""
Unit tests for UOIResearchBotV25._resolve_term_dom_value.

Mirrors test_resolve_campus.py exactly — the algorithm is identical for terms.
The test subjects use term_code="4262" (Spring 2026) as the primary fixture.

Resolution order under test:
  Pass 1 — exact value match (term_code == option value attribute)
  Pass 2 — term_name is a substring of option text (case-insensitive)
  Pass 3 — option text is a substring of term_name (case-insensitive)
  No-match — None returned; warning logged
"""

import logging
import pytest

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Pass 1: Exact value match
# ---------------------------------------------------------------------------

async def test_exact_match_returns_term_code(bot, mock_page):
    """
    When the term code '4262' appears as a DOM option value,
    Pass 1 must return it immediately.
    """
    mock_page.evaluate.return_value = [
        {"value": "4262", "text": "Spring 2026"},
        {"value": "4258", "text": "Fall 2025"},
    ]
    result = await bot._resolve_term_dom_value(mock_page, "4262", "Spring 2026")
    assert result == "4262"


async def test_exact_match_returns_value_not_text(bot, mock_page):
    """Return value must be the option VALUE attribute, not the display text."""
    mock_page.evaluate.return_value = [
        {"value": "4262", "text": "Spring 2026"},
    ]
    result = await bot._resolve_term_dom_value(mock_page, "4262", "Spring 2026")
    assert result == "4262"
    assert result != "Spring 2026"


async def test_exact_match_second_option(bot, mock_page):
    """Exact match must be found even when the matching option is not first."""
    mock_page.evaluate.return_value = [
        {"value": "4258", "text": "Fall 2025"},
        {"value": "4262", "text": "Spring 2026"},
    ]
    result = await bot._resolve_term_dom_value(mock_page, "4262", "Spring 2026")
    assert result == "4262"


# ---------------------------------------------------------------------------
# Pass 2: term_name is a substring of option text
# ---------------------------------------------------------------------------

async def test_fuzzy_pass2_name_in_label(bot, mock_page):
    """
    'Spring 2026' (term_name) contained in 'Spring 2026 Semester' (label).
    DOM value is 'SPR2026', not the API code '4262'.
    """
    mock_page.evaluate.return_value = [
        {"value": "SPR2026", "text": "Spring 2026 Semester"},
    ]
    result = await bot._resolve_term_dom_value(mock_page, "4262", "Spring 2026")
    assert result == "SPR2026"


async def test_fuzzy_pass2_case_insensitive(bot, mock_page):
    """Case difference must not prevent fuzzy match."""
    mock_page.evaluate.return_value = [
        {"value": "SPR2026", "text": "SPRING 2026"},
    ]
    result = await bot._resolve_term_dom_value(mock_page, "4262", "Spring 2026")
    assert result == "SPR2026"


async def test_fuzzy_pass2_returns_dom_value_not_api_code(bot, mock_page):
    """The resolved value must be the actual DOM value, not the hardcoded term code."""
    mock_page.evaluate.return_value = [
        {"value": "SPRING_SEMESTER_26", "text": "Spring 2026 Academic Term"},
    ]
    result = await bot._resolve_term_dom_value(mock_page, "4262", "Spring 2026")
    assert result == "SPRING_SEMESTER_26"
    assert result != "4262"


# ---------------------------------------------------------------------------
# Pass 3: option text is a substring of term_name
# ---------------------------------------------------------------------------

async def test_fuzzy_pass3_label_in_name(bot, mock_page):
    """
    'Fall' (option label) contained in 'Fall 2025' (term_name).
    """
    mock_page.evaluate.return_value = [
        {"value": "FAL99", "text": "Fall"},
    ]
    result = await bot._resolve_term_dom_value(mock_page, "4258", "Fall 2025")
    assert result == "FAL99"


async def test_fuzzy_pass3_case_insensitive(bot, mock_page):
    mock_page.evaluate.return_value = [
        {"value": "FAL99", "text": "FALL"},
    ]
    result = await bot._resolve_term_dom_value(mock_page, "4258", "Fall 2025")
    assert result == "FAL99"


# ---------------------------------------------------------------------------
# Pass 1 takes precedence over fuzzy
# ---------------------------------------------------------------------------

async def test_exact_match_wins_over_fuzzy(bot, mock_page):
    """
    When both exact and fuzzy would match, Pass 1 (exact) wins.
    """
    mock_page.evaluate.return_value = [
        {"value": "4262", "text": "Spring 2026"},
        {"value": "SPR_EXTRA", "text": "Spring 2026 Extended Session"},
    ]
    result = await bot._resolve_term_dom_value(mock_page, "4262", "Spring 2026")
    assert result == "4262"


# ---------------------------------------------------------------------------
# No match: all passes fail
# ---------------------------------------------------------------------------

async def test_no_match_returns_none(bot, mock_page):
    """When no option matches, must return None (triggers campus skip)."""
    mock_page.evaluate.return_value = [
        {"value": "9999", "text": "Summer 1990"},
        {"value": "8888", "text": "Winter 1985"},
    ]
    result = await bot._resolve_term_dom_value(mock_page, "4262", "Spring 2026")
    assert result is None


async def test_no_match_logs_warning(bot, mock_page, caplog):
    """Warning with 'could not resolve' must be logged on no-match."""
    mock_page.evaluate.return_value = [
        {"value": "9999", "text": "Summer 1990"},
    ]
    with caplog.at_level(logging.WARNING):
        await bot._resolve_term_dom_value(mock_page, "4262", "Spring 2026")
    messages = " ".join(r.message for r in caplog.records).lower()
    assert "could not resolve" in messages


# ---------------------------------------------------------------------------
# Empty dropdown
# ---------------------------------------------------------------------------

async def test_empty_options_returns_none(bot, mock_page):
    """When term dropdown is empty (AJAX not completed), must return None."""
    mock_page.evaluate.return_value = []
    result = await bot._resolve_term_dom_value(mock_page, "4262", "Spring 2026")
    assert result is None


async def test_empty_options_logs_error(bot, mock_page, caplog):
    """Error-level log with 'no options' must be emitted for empty dropdown."""
    mock_page.evaluate.return_value = []
    with caplog.at_level(logging.ERROR):
        await bot._resolve_term_dom_value(mock_page, "4262", "Spring 2026")
    messages = " ".join(r.message for r in caplog.records).lower()
    assert "no options" in messages


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------

async def test_single_option_exact_match(bot, mock_page):
    mock_page.evaluate.return_value = [{"value": "4262", "text": "Spring 2026"}]
    result = await bot._resolve_term_dom_value(mock_page, "4262", "Spring 2026")
    assert result == "4262"


async def test_single_option_fuzzy_match(bot, mock_page):
    mock_page.evaluate.return_value = [{"value": "SP26_DOM", "text": "Spring 2026"}]
    result = await bot._resolve_term_dom_value(mock_page, "4262", "Spring 2026")
    assert result == "SP26_DOM"


async def test_all_term_codes_in_map_are_digit_strings():
    """Regression: term codes used in resolution calls must be valid digit strings."""
    from main import TERM_MAP
    for code in TERM_MAP:
        assert code.isdigit(), f"Term code {code!r} is not a digit string"
