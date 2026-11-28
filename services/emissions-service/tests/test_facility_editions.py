"""GET /facilities/editions: the date of the last update of each edition of the register, which the
legal notice of Open Data Euskadi asks to mention with the data."""

from datetime import date


def test_each_edition_of_the_register_comes_with_its_date_and_no_other_source(client, add_update):
    add_update("eprtr_air", 1902, date(1903, 5, 1))
    add_update("eprtr_air", 1901, date(1902, 4, 1))
    add_update("inventory", 1901, date(1902, 9, 9))

    response = client.get("/facilities/editions")

    assert response.status_code == 200
    ours = [edition for edition in response.json() if edition["year"] < 1950]
    assert ours == [
        {"year": 1901, "updated_on": "1902-04-01"},
        {"year": 1902, "updated_on": "1903-05-01"},
    ]
