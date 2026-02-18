"""
Shared pytest fixtures for the UOI scraper test suite.

All async-capable fixtures use the standard pytest fixture protocol.
pytest-asyncio with asyncio_mode="auto" handles the event loop automatically.
"""

import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import main
from main import UOIResearchBotV25


# ---------------------------------------------------------------------------
# Bot instance
# ---------------------------------------------------------------------------

@pytest.fixture
def bot() -> UOIResearchBotV25:
    """
    A fresh UOIResearchBotV25 with predictable keyword/term for every test.
    keyword="Data Science", term="4262" (Spring 2026).
    """
    return UOIResearchBotV25(keyword="Data Science", term="4262")


# ---------------------------------------------------------------------------
# Mock Playwright Page
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_page() -> AsyncMock:
    """
    AsyncMock standing in for playwright.async_api.Page.
    Pre-configured so all methods the bot touches succeed silently by default.
    Individual tests override .evaluate.return_value etc. as needed.
    """
    page = AsyncMock()
    page.click.return_value = None
    page.select_option.return_value = None
    page.evaluate.return_value = []   # _read_select_options default: empty list
    page.screenshot.return_value = None
    page.wait_for_function.return_value = None
    page.keyboard = AsyncMock()
    page.keyboard.press.return_value = None
    # page.on() is synchronous in real Playwright — override AsyncMock default
    page.on = MagicMock()
    return page


# ---------------------------------------------------------------------------
# Temporary output directory
# ---------------------------------------------------------------------------

@pytest.fixture
def tmp_output(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """
    Redirects main.OUTPUT_DIR and main.DEBUG_DIR to a temporary directory
    so _save() and _screenshot() never touch the real Output/ folder.
    Returns the temp output root.
    """
    debug = tmp_path / "Debug"
    debug.mkdir(parents=True)
    monkeypatch.setattr(main, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(main, "DEBUG_DIR", debug)
    return tmp_path


# ---------------------------------------------------------------------------
# Sample data fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_course_section() -> dict:
    """A minimal but complete CourseSection dict for _save() tests."""
    return {
        "Campus": "Bloomington",
        "Semester": "Spring 2026",
        "Course_Code": "INFO-I501",
        "Course_Title": "Data Science Foundations",
        "Class_Number": "12345",
        "Instructor": "Dr. Jane Doe",
        "Enrolled": 22,
        "Credits": "3",
    }


@pytest.fixture
def campus_options_exact() -> list:
    """DOM options where the CAMPUS_MAP key IS the option value attribute."""
    return [
        {"value": "IUINA", "text": "IU Indianapolis"},
        {"value": "IUBBLO", "text": "IU Bloomington"},
        {"value": "IUEAS", "text": "IU East"},
    ]


@pytest.fixture
def campus_options_fuzzy() -> list:
    """DOM options where the CAMPUS_MAP key is NOT the option value attribute."""
    return [
        {"value": "BLO001", "text": "IU Bloomington Campus"},
        {"value": "EAS002", "text": "Indiana University East"},
        {"value": "KOK003", "text": "Kokomo, IU"},
    ]


@pytest.fixture
def term_options_exact() -> list:
    """DOM options where the TERM_MAP key IS the option value attribute."""
    return [
        {"value": "4262", "text": "Spring 2026"},
        {"value": "4258", "text": "Fall 2025"},
    ]


@pytest.fixture
def term_options_fuzzy() -> list:
    """DOM options where the term code is NOT the DOM value attribute."""
    return [
        {"value": "SPR2026", "text": "Spring 2026 Semester"},
        {"value": "FAL2025", "text": "Fall 2025"},
    ]
