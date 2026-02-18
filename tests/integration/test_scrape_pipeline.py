"""
Integration tests for UOIResearchBotV25.scrape().

These tests verify the orchestration CONTRACT of scrape() — specifically:
- When campus DOM resolution fails → _select_campus is never called
- When term AJAX population times out → _resolve_term_dom_value is never called
- When scrape() finishes (with or without data) → _save() is always called

The full Playwright async context manager chain is mocked via _build_playwright_mock().
Individual bot methods are patched with mocker.patch.object to inject controlled
return values without triggering real browser interactions.

asyncio.sleep is always patched so tests run instantly.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Playwright mock factory
# ---------------------------------------------------------------------------

def _build_playwright_mock(mocker, mock_page: AsyncMock) -> None:
    """
    Constructs the full Playwright async context manager chain and patches
    main.async_playwright to return it.

    Chain: async_playwright() -> __aenter__ -> p
           p.chromium.launch() -> browser
           browser.new_context() -> context
           context.new_page() -> mock_page
    """
    mock_browser = AsyncMock()
    mock_browser.close.return_value = None

    mock_context = AsyncMock()
    mock_context.new_page.return_value = mock_page
    mock_context.add_init_script.return_value = None
    mock_browser.new_context.return_value = mock_context

    mock_chromium = AsyncMock()
    mock_chromium.launch.return_value = mock_browser

    mock_playwright = AsyncMock()
    mock_playwright.chromium = mock_chromium
    mock_playwright.__aenter__.return_value = mock_playwright
    mock_playwright.__aexit__.return_value = None

    mocker.patch("main.async_playwright", return_value=mock_playwright)


# ---------------------------------------------------------------------------
# Test: campus DOM resolution fails → campus is skipped
# ---------------------------------------------------------------------------

async def test_scrape_skips_campus_when_resolve_returns_none(
    bot, mock_page, mocker, tmp_output
):
    """
    When _resolve_campus_dom_value returns None for every campus,
    _select_campus must never be awaited — all campuses are skipped cleanly.
    """
    mocker.patch("main.asyncio.sleep")
    mocker.patch.object(bot, "_resolve_campus_dom_value", return_value=None)
    select_campus_mock = mocker.patch.object(bot, "_select_campus")
    mocker.patch.object(bot, "_screenshot")
    mocker.patch.object(bot, "_save")

    mock_page.goto.return_value = None
    _build_playwright_mock(mocker, mock_page)

    await bot.scrape()

    select_campus_mock.assert_not_awaited()


# ---------------------------------------------------------------------------
# Test: term AJAX times out → term resolution is never attempted
# ---------------------------------------------------------------------------

async def test_scrape_skips_term_resolution_when_ajax_times_out(
    bot, mock_page, mocker, tmp_output
):
    """
    When _wait_for_term_options returns False (timeout), the campus loop
    must skip to the next campus without calling _resolve_term_dom_value.
    """
    mocker.patch("main.asyncio.sleep")
    mocker.patch.object(bot, "_resolve_campus_dom_value", return_value="SOME_DOM_VALUE")
    mocker.patch.object(bot, "_select_campus")
    mocker.patch.object(bot, "_wait_for_term_options", return_value=False)
    resolve_term_mock = mocker.patch.object(bot, "_resolve_term_dom_value")
    mocker.patch.object(bot, "_screenshot")
    mocker.patch.object(bot, "_save")

    mock_page.goto.return_value = None
    _build_playwright_mock(mocker, mock_page)

    await bot.scrape()

    resolve_term_mock.assert_not_awaited()


# ---------------------------------------------------------------------------
# Test: _save() is always called at the end
# ---------------------------------------------------------------------------

async def test_scrape_always_calls_save_after_loop(
    bot, mock_page, mocker, tmp_output
):
    """
    _save() must be called exactly once at the end of scrape(),
    regardless of whether any campus succeeded or failed.
    """
    mocker.patch("main.asyncio.sleep")
    mocker.patch.object(bot, "_resolve_campus_dom_value", return_value=None)
    mocker.patch.object(bot, "_screenshot")
    save_mock = mocker.patch.object(bot, "_save")

    mock_page.goto.return_value = None
    _build_playwright_mock(mocker, mock_page)

    await bot.scrape()

    save_mock.assert_called_once()


# ---------------------------------------------------------------------------
# Test: term resolution None → term selection skipped
# ---------------------------------------------------------------------------

async def test_scrape_skips_term_selection_when_term_resolve_returns_none(
    bot, mock_page, mocker, tmp_output
):
    """
    When _resolve_term_dom_value returns None (term not found in DOM),
    _select_term must never be awaited for that campus.
    """
    mocker.patch("main.asyncio.sleep")
    mocker.patch.object(bot, "_resolve_campus_dom_value", return_value="SOME_DOM_VALUE")
    mocker.patch.object(bot, "_select_campus")
    mocker.patch.object(bot, "_wait_for_term_options", return_value=True)
    mocker.patch.object(bot, "_get_available_terms", return_value=["4262"])
    mocker.patch.object(bot, "_resolve_term_dom_value", return_value=None)
    select_term_mock = mocker.patch.object(bot, "_select_term")
    mocker.patch.object(bot, "_screenshot")
    mocker.patch.object(bot, "_save")

    mock_page.goto.return_value = None
    _build_playwright_mock(mocker, mock_page)

    await bot.scrape()

    select_term_mock.assert_not_awaited()


# ---------------------------------------------------------------------------
# Test: resolved term DOM value flows to _select_term
# ---------------------------------------------------------------------------

async def test_scrape_passes_resolved_term_dom_value_to_select_term(
    bot, mock_page, mocker, tmp_output
):
    """
    When _resolve_term_dom_value returns a DOM value, that exact value
    must be passed to _select_term (not the raw self.term API code).
    This is the core of the term selection fix.

    Strategy: _select_term raises a sentinel exception after being called.
    The outer except block in scrape() catches it and moves to the next campus,
    so we never need to mock the search/response chain. We then verify
    _select_term was called with the correct DOM value before raising.
    """
    mocker.patch("main.asyncio.sleep")
    mocker.patch.object(bot, "_resolve_campus_dom_value", return_value="SOME_DOM_VALUE")
    mocker.patch.object(bot, "_select_campus")
    mocker.patch.object(bot, "_wait_for_term_options", return_value=True)
    mocker.patch.object(bot, "_get_available_terms", return_value=["4262"])
    mocker.patch.object(bot, "_resolve_term_dom_value", return_value="SPR2026_DOM")
    mocker.patch.object(bot, "_screenshot")
    mocker.patch.object(bot, "_save")

    # Track the call and then raise to abort this campus's processing.
    # The outer except block in scrape() will catch it and continue to the next campus.
    term_calls: list = []

    async def _track_and_abort(page, term_value):
        term_calls.append(term_value)
        raise RuntimeError("test: abort after term selection")

    mocker.patch.object(bot, "_select_term", side_effect=_track_and_abort)

    mock_page.goto.return_value = None
    _build_playwright_mock(mocker, mock_page)

    await bot.scrape()

    # _select_term must have been called at least once (once per campus
    # that passes term resolution) and the first call must carry the resolved value.
    assert len(term_calls) > 0
    assert term_calls[0] == "SPR2026_DOM"
