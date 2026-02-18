"""
Unit tests for UOIResearchBotV25._select_term.

Mirror of test_select_campus.py — focus-then-select pattern targeting SEL_TERM.
page.click() was removed from both select methods because it opens the native
Chromium dropdown popup and blocks React's event handlers.
"""

import pytest
from main import SEL_TERM

pytestmark = pytest.mark.unit


async def test_focus_targets_sel_term(bot, mock_page, mocker):
    """Step 1: focus must target the term selector (not click)."""
    mocker.patch("main.asyncio.sleep")
    await bot._select_term(mock_page, "4262")
    mock_page.focus.assert_awaited_once_with(SEL_TERM)


async def test_click_is_not_called(bot, mock_page, mocker):
    """page.click must NOT be called for the term dropdown."""
    mocker.patch("main.asyncio.sleep")
    await bot._select_term(mock_page, "4262")
    mock_page.click.assert_not_awaited()


async def test_select_option_called_with_correct_args(bot, mock_page, mocker):
    """Step 2: select_option must receive (SEL_TERM, term_value)."""
    mocker.patch("main.asyncio.sleep")
    await bot._select_term(mock_page, "4262")
    mock_page.select_option.assert_awaited_once_with(SEL_TERM, "4262")


async def test_evaluate_receives_sel_term_and_value(bot, mock_page, mocker):
    """Step 3: evaluate arg must be [SEL_TERM, term_value]."""
    mocker.patch("main.asyncio.sleep")
    await bot._select_term(mock_page, "4262")
    call_args = mock_page.evaluate.call_args.args[1]
    assert call_args == [SEL_TERM, "4262"]


async def test_three_sleep_calls(bot, mock_page, mocker):
    """Exactly 3 asyncio.sleep calls — one after each step."""
    sleep_mock = mocker.patch("main.asyncio.sleep")
    await bot._select_term(mock_page, "4262")
    assert sleep_mock.await_count == 3


async def test_different_term_value_flows_through(bot, mock_page, mocker):
    """Non-default term values must propagate to all three steps correctly."""
    mocker.patch("main.asyncio.sleep")
    await bot._select_term(mock_page, "SPR2026_DOM")
    mock_page.select_option.assert_awaited_once_with(SEL_TERM, "SPR2026_DOM")
    call_args = mock_page.evaluate.call_args.args[1]
    assert call_args[1] == "SPR2026_DOM"


async def test_focus_before_select_option(bot, mock_page, mocker):
    """focus (Step 1) must precede select_option (Step 2)."""
    mocker.patch("main.asyncio.sleep")
    call_order = []

    async def track_focus(*a, **kw):
        call_order.append("focus")

    async def track_select(*a, **kw):
        call_order.append("select")

    mock_page.focus.side_effect = track_focus
    mock_page.select_option.side_effect = track_select

    await bot._select_term(mock_page, "4262")
    assert call_order.index("focus") < call_order.index("select")
