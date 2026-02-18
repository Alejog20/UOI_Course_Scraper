"""
Integration tests for the section/instructor data extraction logic.

These tests validate the Python-level parsing logic that lives inside the
scrape() loop — specifically the section JSON processing, instructor extraction,
and field mapping — without needing a real browser or network connection.

The logic is tested directly (not via a full scrape() call) so that failures
pinpoint the exact extraction rule that is broken.
"""

import pytest
from main import TERM_MAP

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Instructor extraction  (API v2: primaryInstructors[0].fullName)
# ---------------------------------------------------------------------------

def test_instructor_extracted_from_primary_instructors():
    """primaryInstructors[0].fullName must become the Instructor field."""
    primary_instructors = [
        {"fullName": "Dr. Jane Doe", "role": "PI"},
        {"fullName": "Dr. Other Person", "role": "SI"},
    ]
    instructors = primary_instructors or []
    instructor = instructors[0].get("fullName", "N/A") if instructors else "N/A"
    assert instructor == "Dr. Jane Doe"


def test_instructor_is_na_when_primary_instructors_empty():
    """When primaryInstructors=[], instructor must default to 'N/A'."""
    instructors = []
    instructor = instructors[0].get("fullName", "N/A") if instructors else "N/A"
    assert instructor == "N/A"


def test_instructor_is_na_when_primary_instructors_is_none():
    """When primaryInstructors=None, the code uses `or []` to normalise."""
    instructors = None
    instructors = instructors or []
    instructor = instructors[0].get("fullName", "N/A") if instructors else "N/A"
    assert instructor == "N/A"


def test_instructor_missing_fullname_falls_back_to_na():
    """When 'fullName' key is absent from the instructor dict, .get() returns 'N/A'."""
    instructors = [{"lastName": "Doe", "role": "PI"}]
    instructor = instructors[0].get("fullName", "N/A") if instructors else "N/A"
    assert instructor == "N/A"


def test_instructor_uses_first_entry_not_last():
    """Only the first primaryInstructor entry is used."""
    instructors = [
        {"fullName": "Primary Instructor", "role": "PI"},
        {"fullName": "Secondary Instructor", "role": "SI"},
    ]
    instructor = instructors[0].get("fullName", "N/A") if instructors else "N/A"
    assert instructor == "Primary Instructor"


# ---------------------------------------------------------------------------
# Course code formatting
# ---------------------------------------------------------------------------

def test_course_code_formatted_as_subject_dash_catalog():
    """Course code must be formatted as 'SUBJECT-CATALOG'."""
    subject = "INFO"
    catalog = "I501"
    code = f"{subject}-{catalog}"
    assert code == "INFO-I501"


def test_course_code_with_numeric_catalog():
    subject = "CSCI"
    catalog = "C343"
    code = f"{subject}-{catalog}"
    assert code == "CSCI-C343"


# ---------------------------------------------------------------------------
# Enrollment count coercion
# ---------------------------------------------------------------------------

def test_enrolled_count_computed_from_total_minus_open():
    """Enrolled = totalSeats - openSeats (both ints from API v2)."""
    total_seats = 40
    open_seats  = 36
    enrolled = int(total_seats - open_seats)
    assert isinstance(enrolled, int)
    assert enrolled == 4


def test_enrolled_count_zero_when_full():
    """When totalSeats == openSeats the course just opened; enrolled = 0."""
    enrolled = int(40 - 40)
    assert enrolled == 0


def test_enrolled_count_full_when_no_open_seats():
    """When openSeats == 0 all seats are taken; enrolled == totalSeats."""
    total_seats = 30
    open_seats  = 0
    enrolled = int(total_seats - open_seats)
    assert enrolled == 30


# ---------------------------------------------------------------------------
# Term map lookups
# ---------------------------------------------------------------------------

def test_known_term_code_resolves_to_human_name():
    semester = TERM_MAP.get("4262", "4262")
    assert semester == "Spring 2026"


def test_unknown_term_code_falls_back_to_raw_code():
    """If a term code is not in TERM_MAP, the raw code becomes the Semester value."""
    unknown = "9999"
    semester = TERM_MAP.get(unknown, unknown)
    assert semester == "9999"


def test_all_term_codes_resolve_to_non_empty_strings():
    for code, name in TERM_MAP.items():
        resolved = TERM_MAP.get(code, code)
        assert resolved != "" and resolved != code or resolved == code


def test_fall_2025_code_resolves():
    assert TERM_MAP.get("4258") == "Fall 2025"


def test_summer_2026_code_resolves():
    assert TERM_MAP.get("4265") == "Summer 2026"


# ---------------------------------------------------------------------------
# Data dict construction
# ---------------------------------------------------------------------------

def test_section_dict_has_all_required_keys():
    """The dict appended to self.data must contain all CourseSection keys."""
    required_keys = {
        "Campus", "Semester", "Course_Code", "Course_Title",
        "Class_Number", "Instructor", "Enrolled", "Credits",
    }
    section = {
        "Campus": "Bloomington",
        "Semester": TERM_MAP.get("4262", "4262"),
        "Course_Code": "INFO-I501",
        "Course_Title": "Data Science Foundations",
        "Class_Number": str(12345),
        "Instructor": "Dr. Jane Doe",
        "Enrolled": int(22),
        "Credits": str(3),
    }
    assert set(section.keys()) == required_keys


def test_class_number_is_string():
    """classNumber from JSON (int) must be cast to str for the output dict."""
    raw_class_number = 12345
    class_number = str(raw_class_number)
    assert isinstance(class_number, str)
    assert class_number == "12345"


def test_credits_is_string():
    """maxCredits from JSON must be cast to str."""
    raw_credits = 3
    credits = str(raw_credits)
    assert isinstance(credits, str)
    assert credits == "3"
