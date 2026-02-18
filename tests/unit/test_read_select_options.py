"""
Unit tests for UOIResearchBotV25._read_select_options.

This is a thin wrapper around page.evaluate(); tests confirm:
- The evaluate result is forwarded transparently.
- The selector is passed as the second argument (not interpolated into JS).
- evaluate() is called exactly once per invocation.
"""

import pytest
from main import SEL_CAMPUS, SEL_TERM

pytestmark = pytest.mark.unit


async def test_returns_evaluate_result(bot, mock_page):
    expected = [{"value": "IUINA", "text": "IU Indianapolis"}]
    mock_page.evaluate.return_value = expected
    result = await bot._read_select_options(mock_page, SEL_CAMPUS)
    assert result == expected


async def test_returns_empty_list_when_evaluate_returns_empty(bot, mock_page):
    mock_page.evaluate.return_value = []
    result = await bot._read_select_options(mock_page, SEL_TERM)
    assert result == []


async def test_evaluate_called_exactly_once(bot, mock_page):
    mock_page.evaluate.return_value = []
    await bot._read_select_options(mock_page, SEL_CAMPUS)
    mock_page.evaluate.assert_awaited_once()


async def test_campus_selector_passed_as_argument(bot, mock_page):
    """Selector must be the second positional arg to evaluate (not string-interpolated)."""
    mock_page.evaluate.return_value = []
    await bot._read_select_options(mock_page, SEL_CAMPUS)
    call_args = mock_page.evaluate.call_args
    assert call_args.args[1] == SEL_CAMPUS


async def test_term_selector_passed_as_argument(bot, mock_page):
    mock_page.evaluate.return_value = []
    await bot._read_select_options(mock_page, SEL_TERM)
    call_args = mock_page.evaluate.call_args
    assert call_args.args[1] == SEL_TERM


async def test_multi_option_result_forwarded(bot, mock_page):
    options = [
        {"value": "IUINA", "text": "IU Indianapolis"},
        {"value": "IUBBLO", "text": "IU Bloomington"},
    ]
    mock_page.evaluate.return_value = options
    result = await bot._read_select_options(mock_page, SEL_CAMPUS)
    assert len(result) == 2
    assert result[0]["value"] == "IUINA"
