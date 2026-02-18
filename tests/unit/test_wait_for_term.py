"""
Unit tests for UOIResearchBotV25._wait_for_term_options.

This method polls the Term dropdown until it has >1 option (AJAX success)
or times out after TERM_WAIT_MS milliseconds.

Critical invariant: PlaywrightTimeoutError must be caught internally and
translated to a False return — it must never escape to the caller.
"""

import pytest
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from main import TERM_WAIT_MS

pytestmark = pytest.mark.unit


async def test_returns_true_when_wait_succeeds(bot, mock_page):
    """Normal completion (options found): must return True."""
    mock_page.wait_for_function.return_value = None
    result = await bot._wait_for_term_options(mock_page)
    assert result is True


async def test_returns_false_on_playwright_timeout(bot, mock_page):
    """PlaywrightTimeoutError from wait_for_function: must return False."""
    mock_page.wait_for_function.side_effect = PlaywrightTimeoutError("timeout")
    result = await bot._wait_for_term_options(mock_page)
    assert result is False


async def test_timeout_error_does_not_propagate(bot, mock_page):
    """PlaywrightTimeoutError must be caught; no exception escapes to the caller."""
    mock_page.wait_for_function.side_effect = PlaywrightTimeoutError("timeout")
    try:
        await bot._wait_for_term_options(mock_page)
    except Exception as exc:
        pytest.fail(f"Exception escaped _wait_for_term_options: {type(exc).__name__}: {exc}")


async def test_passes_term_wait_ms_as_timeout(bot, mock_page):
    """The timeout keyword argument must equal TERM_WAIT_MS (45000)."""
    mock_page.wait_for_function.return_value = None
    await bot._wait_for_term_options(mock_page)
    _, kwargs = mock_page.wait_for_function.call_args
    assert kwargs.get("timeout") == TERM_WAIT_MS


async def test_js_function_references_term_selector_id(bot, mock_page):
    """The polled JS function must reference the correct select element ID."""
    mock_page.wait_for_function.return_value = None
    await bot._wait_for_term_options(mock_page)
    js_fn = mock_page.wait_for_function.call_args.args[0]
    assert "cs-term-search__select" in js_fn


async def test_wait_for_function_called_exactly_once(bot, mock_page):
    """Must call wait_for_function exactly once per invocation."""
    mock_page.wait_for_function.return_value = None
    await bot._wait_for_term_options(mock_page)
    mock_page.wait_for_function.assert_awaited_once()
