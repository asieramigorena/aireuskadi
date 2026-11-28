"""Bring the database to the latest version, with the migrations of Alembic (``migrations/versions``):
the tables of ``core`` and ``auth``, their indexes and the ``unit_indicator`` view.

A change of the models is a new migration (``packages/db/alembic.ini`` says how to write one), so
that a database with data is changed and never recreated.

Command line: ``aireuskadi-db-init`` reads the database URL from ``DATABASE_URL``. If
``POSTGRES_READER_USER`` and ``POSTGRES_READER_PASSWORD`` are set it also creates (or updates) the
read-only role of the services that only read, and with ``POSTGRES_AUTH_USER`` and
``POSTGRES_AUTH_PASSWORD`` the role of the auth service, see ``roles.py``. It always loads the WHO guideline
values (``who.py``) and refreshes the view that divides by them.
"""

import os
import sys

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from aireuskadi_db.base import SCHEMA
from aireuskadi_db.roles import create_auth_role, create_reader_role
from aireuskadi_db.who import seed_who_guidelines


def migrate(engine: Engine) -> None:
    """Apply the migrations that the database does not have yet. Safe to run again."""
    config = Config()
    config.set_main_option("script_location", "aireuskadi_db:migrations")
    with engine.begin() as conn:
        config.attributes["connection"] = conn
        command.upgrade(config, "head")


def main() -> None:
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("DATABASE_URL is not set, e.g. postgresql+psycopg://user:password@host:5432/db")
    engine = create_engine(url)
    migrate(engine)
    print(f"Schema {SCHEMA} is ready")

    # The reference values of the WHO, and the view that divides by them.
    with Session(engine) as session, session.begin():
        seed_who_guidelines(session)
        session.execute(text(f"REFRESH MATERIALIZED VIEW {SCHEMA}.unit_indicator"))
    print("WHO guidelines (2021) are loaded")

    # The read-only role of the services that only read, and the role of the auth service, which
    # reads the accounts. Both variables or neither: half of the credentials is a mistake, and
    # guessing the other half would be worse than stopping.
    roles = [
        ("READER", create_reader_role, "it can only read"),
        ("AUTH", create_auth_role, "it reads the accounts"),
    ]
    for kind, create_role, what in roles:
        user = os.environ.get(f"POSTGRES_{kind}_USER")
        password = os.environ.get(f"POSTGRES_{kind}_PASSWORD")
        if user or password:
            if not (user and password):
                sys.exit(f"Set both POSTGRES_{kind}_USER and POSTGRES_{kind}_PASSWORD, or neither")
            create_role(engine, user, password)
            print(f"Role {user} is ready ({what})")
