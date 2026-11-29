"""How Alembic reaches the database. `migrate()` (schema.py) gives it the connection; the command
line of Alembic (`uv run alembic -c packages/db/alembic.ini ...`) uses DATABASE_URL."""

import os

from alembic import context
from geoalchemy2 import alembic_helpers
from sqlalchemy import create_engine

from aireuskadi_db.base import AUTH_SCHEMA, SCHEMA, Base


def include_object(obj, name, type_, reflected, compare_to):
    """What Alembic compares with the models: only the tables of core and auth. PostGIS keeps
    tables of its own (spatial_ref_sys, the ones of the tiger geocoder) and a migration must never
    drop them."""
    if type_ == "table" and getattr(obj, "schema", None) not in (SCHEMA, AUTH_SCHEMA):
        return False
    return alembic_helpers.include_object(obj, name, type_, reflected, compare_to)


def run(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        include_schemas=True,
        include_object=include_object,
        # The columns of PostGIS are written as GeoAlchemy2 types, with their spatial indexes.
        process_revision_directives=alembic_helpers.writer,
        render_item=alembic_helpers.render_item,
    )
    with context.begin_transaction():
        context.run_migrations()


connection = context.config.attributes.get("connection")
if connection is not None:
    run(connection)
else:
    with create_engine(os.environ["DATABASE_URL"]).connect() as conn:
        run(conn)
        conn.commit()
