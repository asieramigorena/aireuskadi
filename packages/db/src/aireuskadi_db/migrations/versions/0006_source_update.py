"""The date of the last update of each edition of a source, in a table that the services can read.

The legal notice of Open Data Euskadi asks to mention the date of the last update of the data. It
was kept in core.ingestion_run, which the services cannot read (it holds URLs and error texts):
that column, which nothing read, goes.

Revision ID: 0006
Revises: 0005
Created: 2026-11-28
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "source_update",
        sa.Column("source", sa.String(50), primary_key=True, comment="eprtr_air, inventory"),
        sa.Column("edition", sa.SmallInteger(), primary_key=True, comment="the year"),
        sa.Column("updated_on", sa.Date(), nullable=False),
        schema="core",
    )
    op.drop_column("ingestion_run", "source_updated_at", schema="core")


def downgrade() -> None:
    op.add_column(
        "ingestion_run",
        sa.Column(
            "source_updated_at",
            sa.Date(),
            comment="last update of the data, as the source's catalog says; null if unknown",
        ),
        schema="core",
    )
    op.drop_table("source_update", schema="core")
