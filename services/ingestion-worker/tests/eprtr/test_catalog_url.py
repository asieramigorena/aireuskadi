"""The catalog page of each edition of the register, where the date of its last update is."""

import pytest
from ingestion_worker.eprtr.run import catalog_url


@pytest.mark.parametrize(
    ("year", "page"),
    [
        # Until 2020 the register was published as "EPER Euskadi / E-PRTR", at another address.
        (2020, "registro-vasco-de-emisiones-y-fuentes-contaminantes-del-2020-eper-euskadi-e-prtr"),
        (2021, "registro-de-emisiones-y-transferencias-de-contaminantes-del-2021-prtr"),
    ],
)
def test_each_edition_has_the_address_of_its_catalog_page(year, page):
    assert catalog_url(year) == f"https://opendata.euskadi.eus/catalogo/-/{page}/"
