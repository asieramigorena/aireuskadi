"""Database fixtures. Tests that use `session` are skipped without DATABASE_URL."""

import os

import pytest
from aireuskadi_db import IngestionRun, migrate
from fakes import layers
from ingestion_worker.boundaries.layers import load_boundaries
from sqlalchemy import create_engine, make_url, select, text
from sqlalchemy.orm import Session


@pytest.fixture
def session():
    """A session on the real database; whatever the test writes is rolled back at the end."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL is not set")
    engine = create_engine(url)
    migrate(engine)
    with Session(engine) as session:
        yield session
        session.rollback()


@pytest.fixture
def engine():
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL is not set")
    # The cleanup below deletes the whole inventory: only ever on the database of the tests, which
    # the plugin `testing` (packages/db/tests) points DATABASE_URL to.
    if not (make_url(url).database or "").endswith("_test"):
        pytest.skip("DATABASE_URL is not the database of the tests (run pytest from the root)")
    engine = create_engine(url)
    migrate(engine)
    with Session(engine) as session:
        first_run = session.scalar(select(IngestionRun.id).order_by(IngestionRun.id.desc()))
    yield engine
    with engine.begin() as conn:
        conn.execute(
            text(
                "DELETE FROM core.facility_emission WHERE facility_id IN "
                "(SELECT id FROM core.facility WHERE nima LIKE 'T0000000%')"
            )
        )
        conn.execute(text("DELETE FROM core.facility WHERE nima LIKE 'T0000000%'"))
        conn.execute(
            text(
                "DELETE FROM core.measurement WHERE station_id IN "
                "(SELECT id FROM core.station WHERE code LIKE 'T-%')"
            )
        )
        conn.execute(text("DELETE FROM core.station WHERE code LIKE 'T-%'"))
        conn.execute(text("DELETE FROM core.municipality WHERE ine_code = '99001'"))
        conn.execute(text("DELETE FROM core.district WHERE code = '9901'"))
        conn.execute(text("DELETE FROM core.territory WHERE code = '99'"))
        # The inventory is one dataset that a load replaces whole: the tests own all of it here.
        conn.execute(text("DELETE FROM core.inventory_emission"))
        conn.execute(text("DELETE FROM core.activity_sector"))
        conn.execute(text("DELETE FROM core.source_update"))
        conn.execute(text("DELETE FROM core.ingestion_run WHERE id > :id"), {"id": first_run or 0})
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("REFRESH MATERIALIZED VIEW CONCURRENTLY core.unit_indicator"))


@pytest.fixture
def boundaries(engine):
    with Session(engine) as session:
        load_boundaries(session, *layers())
        session.commit()
