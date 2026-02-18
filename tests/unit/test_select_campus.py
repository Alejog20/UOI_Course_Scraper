"""
Unit tests for UOIResearchBotV25._select_campus.

The method performs a three-step interaction:
  Step 1: page.focus(SEL_CAMPUS)   -- focus without opening native popup
  Step 2: page.select_option(SEL_CAMPUS, dom_value)
  Step 3: page.evaluate(..., [SEL_CAMPUS, dom_value])  -- React dispatch

The click-based approach was retired because page.click() on a native
<select> opens Chromium's native dropdown popup.  While the popup is open
React's event handlers are blocked, so the term AJAX never fires.
page.focus() focuses the element without opening the popup.

asyncio.sleep is patched at the main module level to eliminate delays.
"""

import pytest
from main import SEL_CAMPUS

pytestmark = pytest.mark.unit


async def test_focus_is_called(bot, mock_page, mocker):
    """Step 1: page.focus must be awaited (replaces click to avoid popup)."""
    mocker.patch("main.asyncio.sleep")
    await bot._select_campus(mock_page, "IUINA")
    mock_page.focus.assert_awaited()


async def test_focus_targets_sel_campus(bot, mock_page, mocker):
    """Step 1: focus must target the campus selector."""
    mocker.patch("main.asyncio.sleep")
    await bot._select_campus(mock_page, "IUINA")
    mock_page.focus.assert_awaited_once_with(SEL_CAMPUS)


async def test_click_is_not_called(bot, mock_page, mocker):
    """page.click must NOT be called — it opens the native popup and blocks React."""
    mocker.patch("main.asyncio.sleep")
    await bot._select_campus(mock_page, "IUINA")
    mock_page.click.assert_not_awaited()


async def test_select_option_called_with_correct_args(bot, mock_page, mocker):
    """Step 2: select_option must receive (SEL_CAMPUS, dom_value)."""
    mocker.patch("main.asyncio.sleep")
    await bot._select_campus(mock_page, "IUBBLO")
    mock_page.select_option.assert_awaited_once_with(SEL_CAMPUS, "IUBBLO")


async def test_evaluate_called_for_react_dispatch(bot, mock_page, mocker):
    """Step 3: page.evaluate must be called at least once for the React dispatch."""
    mocker.patch("main.asyncio.sleep")
    await bot._select_campus(mock_page, "IUINA")
    assert mock_page.evaluate.await_count >= 1


async def test_evaluate_receives_selector_and_value(bot, mock_page, mocker):
    """Step 3: The JS argument must be [SEL_CAMPUS, dom_value]."""
    mocker.patch("main.asyncio.sleep")
    await bot._select_campus(mock_page, "IUINA")
    call_args = mock_page.evaluate.call_args.args[1]
    assert call_args == [SEL_CAMPUS, "IUINA"]


async def test_three_sleep_calls(bot, mock_page, mocker):
    """Exactly 3 asyncio.sleep calls are expected — one after each step."""
    sleep_mock = mocker.patch("main.asyncio.sleep")
    await bot._select_campus(mock_page, "IUINA")
    assert sleep_mock.await_count == 3


async def test_focus_called_before_select_option(bot, mock_page, mocker):
    """Step 1 (focus) must precede Step 2 (select_option) in call order."""
    mocker.patch("main.asyncio.sleep")
    call_order = []

    async def track_focus(*a, **kw):
        call_order.append("focus")

    async def track_select(*a, **kw):
        call_order.append("select")

    mock_page.focus.side_effect = track_focus
    mock_page.select_option.side_effect = track_select

    await bot._select_campus(mock_page, "IUINA")
    assert call_order.index("focus") < call_order.index("select")


async def test_different_dom_value_passed_correctly(bot, mock_page, mocker):
    """Verify that a non-default dom_value flows through all steps."""
    mocker.patch("main.asyncio.sleep")
    await bot._select_campus(mock_page, "SOUTHEAST_DOM")
    mock_page.select_option.assert_awaited_once_with(SEL_CAMPUS, "SOUTHEAST_DOM")
    call_args = mock_page.evaluate.call_args.args[1]
    assert call_args[1] == "SOUTHEAST_DOM"
