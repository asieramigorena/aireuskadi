"""latest_loaded_year and years_without_date against a real PostgreSQL. Skipped without
DATABASE_URL (conftest.py)."""

from datetime import date

from aireuskadi_db import SourceUpdate
from fakes import layers
from ingestion_worker.boundaries.layers import load_boundaries
from ingestion_worker.common.pollutants import seed_pollutants
from ingestion_worker.eprtr.load import load_emissions
from ingestion_worker.eprtr.locate import LocatedEmission
from ingestion_worker.eprtr.parse import Emission
from ingestion_worker.eprtr.years import latest_loaded_year, years_without_date


def test_the_latest_loaded_year_is_the_highest_year_of_the_emissions(session):
    load_boundaries(session, *layers())
    seed_pollutants(session)
    emission = Emission(
        "T000000001", "030402", 1.0, 500_000.0, 4_705_000.0, 2, "A FACTORY", "x", 2099
    )
    load_emissions(session, [LocatedEmission(emission, "99001", -3.0, 42.5)])

    assert latest_loaded_year(session) == 2099  # no real edition has this year


def test_only_the_loaded_years_without_a_date_of_their_last_update_are_listed(session):
    load_boundaries(session, *layers())
    seed_pollutants(session)
    for nima, year in (("T000000001", 2098), ("T000000002", 2099)):
        emission = Emission(nima, "030402", 1.0, 500_000.0, 4_705_000.0, 2, "A FACTORY", "x", year)
        load_emissions(session, [LocatedEmission(emission, "99001", -3.0, 42.5)])
    session.add(SourceUpdate(source="eprtr_air", edition=2099, updated_on=date(2100, 1, 1)))
    session.flush()

    assert 2098 in years_without_date(session)
    assert 2099 not in years_without_date(session)
