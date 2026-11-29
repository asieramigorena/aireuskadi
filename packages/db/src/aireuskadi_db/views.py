"""``unit_indicator``: materialized view with the impact indicators per municipality.

For each municipality, pollutant and year:
- declared_t: emissions declared by the facilities in the municipality (t/year); null when
  no facility declared the pollutant that year (it was only measured): not the same as a
  declared zero
- t_km2: declared_t divided by the municipality area (null when declared_t is)
- who_ratio: mean annual concentration measured by its stations, in ug/m3, divided by the
  WHO annual guideline (latest edition, always in ug/m3); null when there is no station or
  guideline

The worker refreshes it after each load (REFRESH MATERIALIZED VIEW CONCURRENTLY).
"""

from sqlalchemy import Column, MetaData, Numeric, SmallInteger, String, Table

from aireuskadi_db.base import SCHEMA

# Read-only table object for querying the view. It is kept out of Base.metadata
# so that metadata.create_all() does not try to create it as a table.
unit_indicator = Table(
    "unit_indicator",
    MetaData(schema=SCHEMA),
    Column("municipality_code", String(5), primary_key=True),
    Column("pollutant_code", String(20), primary_key=True),
    Column("year", SmallInteger, primary_key=True),
    Column("declared_t", Numeric),
    Column("t_km2", Numeric),
    Column("who_ratio", Numeric),
)
