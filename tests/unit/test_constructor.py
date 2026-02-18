"""
Unit tests for UOIResearchBotV25.__init__.

Verifies that the constructor stores keyword, term, base_url, and data
exactly as specified — nothing more, nothing less.
"""

import pytest
from main import UOIResearchBotV25

pytestmark = pytest.mark.unit


def test_keyword_stored(bot):
    assert bot.keyword == "Data Science"


def test_term_stored(bot):
    assert bot.term == "4262"


def test_base_url_correct(bot):
    assert bot.base_url == "https://sisjee.iu.edu/sisigps-prd/web/igps/course/search/"


def test_data_starts_empty(bot):
    assert bot.data == []


def test_data_is_a_list(bot):
    assert isinstance(bot.data, list)


def test_different_keyword_stored():
    b = UOIResearchBotV25("Machine Learning", "4258")
    assert b.keyword == "Machine Learning"


def test_different_term_stored():
    b = UOIResearchBotV25("Machine Learning", "4258")
    assert b.term == "4258"


def test_two_instances_do_not_share_data_list():
    """Each instance must get its own empty data list, not a shared reference."""
    b1 = UOIResearchBotV25("kw1", "4262")
    b2 = UOIResearchBotV25("kw2", "4262")
    b1.data.append({"Campus": "test"})
    assert b2.data == [], "b2.data was mutated when b1.data was modified"
