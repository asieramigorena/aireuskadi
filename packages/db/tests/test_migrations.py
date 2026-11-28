"""migrate(): the schema is made and changed by the migrations of Alembic (aireuskadi_db/migrations).

Each test has an empty database of its own on the same server, made and dropped here: what is
tested is what happens to a new database, and to one that is already up to date.
Skipped unless DATABASE_URL is set.
"""

import pytest
from aireuskadi_db import SCHEMA, Base, Territory, migrate
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

HEAD = "0006"

# The tables of core in the models (the accounts, in auth, came with 0003).
CORE_TABLES = [table for table in Base.metadata.sorted_tables if table.schema == SCHEMA]


@pytest.fixture
def empty_engine(engine):
    url = engine.url
    name = f"{url.database}_migrations"
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    engine = create_engine(url.set(database=name))
    yield engine
    engine.dispose()
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))


def version(engine):
    with engine.connect() as conn:
        return conn.scalar(text("SELECT version_num FROM alembic_version"))


def test_an_empty_database_gets_the_tables_of_core_and_the_view_already_filled(empty_engine):
    migrate(empty_engine)

    with empty_engine.connect() as conn:
        tables = set(
            conn.scalars(
                text("SELECT table_name FROM information_schema.tables WHERE table_schema = :s"),
                {"s": SCHEMA},
            )
        )
        populated = conn.scalar(
            text("SELECT ispopulated FROM pg_matviews WHERE matviewname = 'unit_indicator'")
        )
    assert {table.name for table in CORE_TABLES} <= tables
    # REFRESH ... CONCURRENTLY, which the worker uses, is refused on a view never filled.
    assert populated is True
    assert version(empty_engine) == HEAD


def test_it_can_run_again_and_changes_nothing(empty_engine):
    migrate(empty_engine)
    with Session(empty_engine) as session:
        session.add(Territory(code="99", name="Kept"))
        session.commit()

    migrate(empty_engine)

    assert version(empty_engine) == HEAD
    with Session(empty_engine) as session:
        assert session.get(Territory, "99").name == "Kept"


def test_the_migrations_make_exactly_what_the_models_say(empty_engine):
    # A model that changes without a migration (or a migration that does not match its model) is a
    # difference here: write the migration (alembic.ini says how).
    migrate(empty_engine)

    # `alembic check` compares them with the settings of migrations/env.py, and raises if they
    # differ.
    config = Config()
    config.set_main_option("script_location", "aireuskadi_db:migrations")
    with empty_engine.connect() as conn:
        config.attributes["connection"] = conn
        command.check(config)


def test_the_time_of_the_measurements_has_a_brin_index(empty_engine):
    # The measurements grow every hour and are asked by time (the latest ones, a year, a range):
    # a BRIN index is tiny and is enough because the rows come in the order of their time.
    migrate(empty_engine)

    with empty_engine.connect() as conn:
        definitions = (
            conn.execute(
                text(
                    "SELECT indexdef FROM pg_indexes WHERE schemaname = 'core' AND tablename = 'measurement'"
                )
            )
            .scalars()
            .all()
        )
    assert any("USING brin (ts)" in definition for definition in definitions)
