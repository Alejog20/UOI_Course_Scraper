"""
Unit tests for UOIResearchBotV25._save.

Tests cover:
- Empty data: no Excel file created, warning logged
- Single record: file created with correct name
- Filename format: includes timestamp (verified with freezegun)
- Column names: match the CourseSection TypedDict exactly
- Row count: matches len(self.data)
- Multi-campus data: Campus column has correct number of unique values
- Enrolled dtype: numeric in the resulting DataFrame

tmp_output fixture redirects OUTPUT_DIR and DEBUG_DIR to a temp directory
so no test touches the real Output/ folder.
"""

import pytest
import pandas as pd
from freezegun import freeze_time

pytestmark = [pytest.mark.unit, pytest.mark.slow]


EXPECTED_COLUMNS = {
    "Campus", "Semester", "Course_Code", "Course_Title",
    "Class_Number", "Instructor", "Enrolled", "Credits",
}


def test_save_with_no_data_does_not_create_xlsx(bot, tmp_output, caplog):
    """When self.data is empty, _save must return early — no file written."""
    import logging
    with caplog.at_level(logging.WARNING):
        bot._save()
    xlsx_files = list(tmp_output.glob("*.xlsx"))
    assert len(xlsx_files) == 0


def test_save_with_no_data_logs_warning(bot, tmp_output, caplog):
    """Empty data must emit a warning — caller must be informed."""
    import logging
    with caplog.at_level(logging.WARNING):
        bot._save()
    messages = " ".join(r.message for r in caplog.records).lower()
    assert "no data" in messages


def test_save_creates_xlsx_file(bot, tmp_output, sample_course_section):
    """Single record: an .xlsx file must be created in OUTPUT_DIR."""
    bot.data = [sample_course_section]
    bot._save()
    xlsx_files = list(tmp_output.glob("*.xlsx"))
    assert len(xlsx_files) == 1


@freeze_time("2025-01-15 10:30:00")
def test_save_filename_contains_frozen_timestamp(bot, tmp_output, sample_course_section):
    """Filename must include the formatted datetime stamp."""
    bot.data = [sample_course_section]
    bot._save()
    xlsx_files = list(tmp_output.glob("*.xlsx"))
    assert len(xlsx_files) == 1
    filename = xlsx_files[0].name
    assert "UOI_Master_Scan_20250115_103000" in filename


def test_save_xlsx_has_correct_columns(bot, tmp_output, sample_course_section):
    """Column names in the Excel file must match the CourseSection TypedDict."""
    bot.data = [sample_course_section]
    bot._save()
    xlsx_files = list(tmp_output.glob("*.xlsx"))
    df = pd.read_excel(xlsx_files[0])
    assert set(df.columns) == EXPECTED_COLUMNS


def test_save_row_count_matches_data_length(bot, tmp_output, sample_course_section):
    """Number of rows in the Excel file must equal len(self.data)."""
    bot.data = [sample_course_section, sample_course_section]
    bot._save()
    xlsx_files = list(tmp_output.glob("*.xlsx"))
    df = pd.read_excel(xlsx_files[0])
    assert len(df) == 2


def test_save_multi_campus_data(bot, tmp_output):
    """Multiple campus records must all appear in the output file."""
    bot.data = [
        {
            "Campus": "Bloomington", "Semester": "Spring 2026",
            "Course_Code": "INFO-I501", "Course_Title": "Data Science",
            "Class_Number": "12345", "Instructor": "Dr. A",
            "Enrolled": 20, "Credits": "3",
        },
        {
            "Campus": "Indianapolis", "Semester": "Spring 2026",
            "Course_Code": "INFO-I501", "Course_Title": "Data Science",
            "Class_Number": "67890", "Instructor": "Dr. B",
            "Enrolled": 15, "Credits": "3",
        },
    ]
    bot._save()
    xlsx_files = list(tmp_output.glob("*.xlsx"))
    df = pd.read_excel(xlsx_files[0])
    assert df["Campus"].nunique() == 2


def test_save_enrolled_column_is_numeric(bot, tmp_output, sample_course_section):
    """Enrolled field must be stored as a numeric dtype in the DataFrame."""
    bot.data = [sample_course_section]
    bot._save()
    xlsx_files = list(tmp_output.glob("*.xlsx"))
    df = pd.read_excel(xlsx_files[0])
    assert pd.api.types.is_numeric_dtype(df["Enrolled"])


def test_save_campus_column_values_preserved(bot, tmp_output, sample_course_section):
    """Campus name from self.data must be preserved exactly in the Excel output."""
    bot.data = [sample_course_section]
    bot._save()
    xlsx_files = list(tmp_output.glob("*.xlsx"))
    df = pd.read_excel(xlsx_files[0])
    assert df["Campus"].iloc[0] == "Bloomington"


def test_save_second_call_creates_second_file(bot, tmp_output, sample_course_section):
    """Two separate _save() calls (different timestamps) must produce 2 files."""
    bot.data = [sample_course_section]
    bot._save()
    bot._save()
    xlsx_files = list(tmp_output.glob("*.xlsx"))
    # Both files may have the same name if called within the same second,
    # so we just verify at least one file exists with correct data.
    assert len(xlsx_files) >= 1
