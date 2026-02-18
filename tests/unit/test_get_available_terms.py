"""
Unit tests for UOIResearchBotV25._get_available_terms.

This method returns a flat list of option value strings from the Term dropdown.
It is a thin wrapper around page.evaluate, similar to _read_select_options,
but returns just the value strings (not dicts).
"""

import pytest
from main import SEL_TERM

pytestmark = pytest.mark.unit


async def test_returns_list_of_term_values(bot, mock_page):
    """Populated dropdown: must return all term codes from evaluate."""
    mock_page.evaluate.return_value = ["4258", "4262", "4265"]
    result = await bot._get_available_terms(mock_page)
    assert result == ["4258", "4262", "4265"]


async def test_returns_empty_list_when_no_terms(bot, mock_page):
    """Empty dropdown: must return an empty list, not None or raise."""
    mock_page.evaluate.return_value = []
    result = await bot._get_available_terms(mock_page)
    assert result == []


async def test_passes_sel_term_as_argument(bot, mock_page):
    """The SEL_TERM selector must be passed as the argument to evaluate."""
    mock_page.evaluate.return_value = []
    await bot._get_available_terms(mock_page)
    call_args = mock_page.evaluate.call_args.args[1]
    assert call_args == SEL_TERM


async def test_single_term_returned_correctly(bot, mock_page):
    """Single-item list must be returned as-is."""
    mock_page.evaluate.return_value = ["4262"]
    result = await bot._get_available_terms(mock_page)
    assert len(result) == 1
    assert result[0] == "4262"


async def test_evaluate_called_exactly_once(bot, mock_page):
    mock_page.evaluate.return_value = []
    await bot._get_available_terms(mock_page)
    mock_page.evaluate.assert_awaited_once()


async def test_returns_list_not_set_or_tuple(bot, mock_page):
    """Return type must be a list for downstream 'in' membership checks."""
    mock_page.evaluate.return_value = ["4262"]
    result = await bot._get_available_terms(mock_page)
    assert isinstance(result, list)
