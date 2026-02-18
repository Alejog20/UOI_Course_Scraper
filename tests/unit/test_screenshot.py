"""
Unit tests for UOIResearchBotV25._screenshot.

Critical properties under test:
- page.screenshot() is called with path under DEBUG_DIR
- Filename encodes the label and a timestamp
- Any exception from page.screenshot is silently suppressed (never propagates)
- full_page=False is passed (viewport-only, per docstring)
"""

import pytest
from freezegun import freeze_time

pytestmark = pytest.mark.unit


async def test_screenshot_calls_page_screenshot(bot, mock_page, tmp_output):
    """Happy path: page.screenshot must be awaited once."""
    await bot._screenshot(mock_page, "test_label")
    mock_page.screenshot.assert_awaited_once()


async def test_screenshot_path_is_under_debug_dir(bot, mock_page, tmp_output):
    """The path keyword arg must be a string path inside DEBUG_DIR."""
    import main
    await bot._screenshot(mock_page, "test_label")
    call_kwargs = mock_page.screenshot.call_args.kwargs
    assert "path" in call_kwargs
    assert str(main.DEBUG_DIR) in call_kwargs["path"]


async def test_screenshot_filename_contains_label(bot, mock_page, tmp_output):
    """The label must appear in the screenshot filename."""
    await bot._screenshot(mock_page, "southeast_timeout")
    call_kwargs = mock_page.screenshot.call_args.kwargs
    assert "southeast_timeout" in call_kwargs["path"]


@freeze_time("2025-01-15 10:30:45")
async def test_screenshot_filename_contains_timestamp(bot, mock_page, tmp_output):
    """Filename must include the formatted timestamp from datetime.now()."""
    await bot._screenshot(mock_page, "campus_error")
    call_kwargs = mock_page.screenshot.call_args.kwargs
    # datetime.now().strftime("%H%M%S") with frozen time → "103045"
    assert "103045" in call_kwargs["path"]


async def test_screenshot_full_page_is_false(bot, mock_page, tmp_output):
    """full_page=False must be passed — viewport-only screenshot per docstring."""
    await bot._screenshot(mock_page, "label")
    call_kwargs = mock_page.screenshot.call_args.kwargs
    assert call_kwargs.get("full_page") is False


async def test_screenshot_exception_is_suppressed(bot, mock_page, tmp_output):
    """
    Any exception from page.screenshot must be silently caught.
    This ensures a screenshot failure never aborts the scrape loop.
    """
    mock_page.screenshot.side_effect = Exception("browser closed unexpectedly")
    try:
        await bot._screenshot(mock_page, "error_label")
    except Exception as exc:
        pytest.fail(f"_screenshot leaked an exception: {type(exc).__name__}: {exc}")


async def test_screenshot_runtime_error_is_suppressed(bot, mock_page, tmp_output):
    """RuntimeError variant of exception suppression."""
    mock_page.screenshot.side_effect = RuntimeError("page is closed")
    try:
        await bot._screenshot(mock_page, "error_label")
    except Exception as exc:
        pytest.fail(f"_screenshot leaked an exception: {type(exc).__name__}: {exc}")


async def test_screenshot_different_labels_produce_different_filenames(
    bot, mock_page, tmp_output
):
    """Two calls with different labels must yield different path strings."""
    await bot._screenshot(mock_page, "label_a")
    path_a = mock_page.screenshot.call_args.kwargs["path"]

    await bot._screenshot(mock_page, "label_b")
    path_b = mock_page.screenshot.call_args.kwargs["path"]

    assert path_a != path_b
