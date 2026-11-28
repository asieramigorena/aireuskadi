"""The date of the last update in the catalog page of a dataset of Open Data Euskadi."""

from datetime import date

import pytest
from fakes import CATALOG_PAGE
from ingestion_worker.common.catalog import updated_on


# The real page is not UTF-8: read as UTF-8, its accent can arrive broken (U+FFFD).
@pytest.mark.parametrize("page", [CATALOG_PAGE, CATALOG_PAGE.replace("&#243;", "\ufffd")])
def test_the_date_of_the_last_update_is_read_and_not_the_one_of_creation(page):
    assert updated_on(page) == date(2026, 9, 28)


@pytest.mark.parametrize(
    "page",
    ["<html>Fecha de creaci&#243;n 20/03/2025</html>", "Fecha de actualizaci&#243;n 31/02/2026"],
)
def test_a_page_without_a_real_date_of_update_gives_none(page):
    assert updated_on(page) is None


def test_a_page_full_of_unclosed_tags_is_read_at_once():
    # With "<[^>]+>" this page took minutes: the time grew with the square of its size.
    assert updated_on("<" * 1_000_000) is None
