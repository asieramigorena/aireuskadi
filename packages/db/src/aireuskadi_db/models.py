"""Tables of the core schema (the data) and of the auth schema (the accounts).

Emissions (kg or t per year, declared by facilities or estimated by the regional
inventory) and concentrations (µg/m3, measured by stations) are kept separate.
Geometries use WGS 84 (EPSG:4326).
"""

from datetime import date, datetime
from decimal import Decimal

from geoalchemy2 import Geometry
from sqlalchemy import (
    CHAR,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aireuskadi_db.base import AUTH_SCHEMA, Base

SRID = 4326


# Administrative units: territory (province) > district (comarca) > municipality.


class Territory(Base):
    __tablename__ = "territory"

    code: Mapped[str] = mapped_column(CHAR(2), primary_key=True, comment="INE province code")
    name: Mapped[str] = mapped_column(String(100))
    geom = mapped_column(Geometry("MULTIPOLYGON", srid=SRID))
    geom_simplified = mapped_column(
        Geometry("MULTIPOLYGON", srid=SRID),
        comment="lighter geometry for the web map, simplified with its whole layer",
    )

    districts: Mapped[list["District"]] = relationship(back_populates="territory")


class District(Base):
    __tablename__ = "district"

    code: Mapped[str] = mapped_column(String(10), primary_key=True)
    territory_code: Mapped[str] = mapped_column(ForeignKey("territory.code"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    geom = mapped_column(Geometry("MULTIPOLYGON", srid=SRID))
    geom_simplified = mapped_column(
        Geometry("MULTIPOLYGON", srid=SRID),
        comment="lighter geometry for the web map, simplified with its whole layer",
    )

    territory: Mapped[Territory] = relationship(back_populates="districts")
    municipalities: Mapped[list["Municipality"]] = relationship(back_populates="district")


class Municipality(Base):
    __tablename__ = "municipality"

    ine_code: Mapped[str] = mapped_column(
        CHAR(5), primary_key=True, comment="INE municipality code"
    )
    district_code: Mapped[str] = mapped_column(ForeignKey("district.code"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    area_km2: Mapped[Decimal] = mapped_column(Numeric(10, 3))
    geom = mapped_column(Geometry("MULTIPOLYGON", srid=SRID))
    geom_simplified = mapped_column(
        Geometry("MULTIPOLYGON", srid=SRID),
        comment="lighter geometry for the web map, simplified with its whole layer",
    )

    district: Mapped[District] = relationship(back_populates="municipalities")
    facilities: Mapped[list["Facility"]] = relationship(back_populates="municipality")
    stations: Mapped[list["Station"]] = relationship(back_populates="municipality")


# Reference data.


class Pollutant(Base):
    __tablename__ = "pollutant"

    code: Mapped[str] = mapped_column(String(20), primary_key=True, comment="NOX, NO2, PM10...")
    name: Mapped[str] = mapped_column(String(100))
    group: Mapped[str | None] = mapped_column(String(50))
    eprtr_code: Mapped[str | None] = mapped_column(
        String(10), unique=True, comment="code in the E-PRTR register, e.g. 030402 for NOx"
    )


class WhoGuideline(Base):
    """WHO air quality guideline value for a pollutant and averaging period."""

    __tablename__ = "who_guideline"

    pollutant_code: Mapped[str] = mapped_column(ForeignKey("pollutant.code"), primary_key=True)
    averaging_period: Mapped[str] = mapped_column(
        String(20), primary_key=True, comment="annual, 24h, 8h, 1h..."
    )
    edition: Mapped[int] = mapped_column(SmallInteger, primary_key=True, comment="e.g. 2021")
    value_ugm3: Mapped[Decimal] = mapped_column(
        Numeric(10, 3),
        comment="always in ug/m3: a guideline published in mg/m3 (CO) is converted when loaded",
    )


class ActivitySector(Base):
    """What emits: road transport, industry, energy... (SNAP / NFR).

    The code is unique within its classification, not across them: SNAP sector 1 and NFR
    sector 1 are different sectors. NFR is hierarchical, so a sector can have a parent.
    """

    __tablename__ = "activity_sector"
    __table_args__ = (UniqueConstraint("classification", "code", name="activity_sector_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(20), comment="SNAP or NFR code")
    classification: Mapped[str] = mapped_column(String(10), comment="SNAP or NFR")
    name: Mapped[str] = mapped_column(String(200))
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("activity_sector.id"), index=True)


# Emissions (mass per year).


class Facility(Base):
    """Industrial facility of the Basque E-PRTR register (Open Data Euskadi)."""

    __tablename__ = "facility"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    municipality_code: Mapped[str] = mapped_column(ForeignKey("municipality.ine_code"), index=True)
    nima: Mapped[str] = mapped_column(String(20), unique=True, comment="NIMA, id in the register")
    name: Mapped[str] = mapped_column(String(300))
    activity: Mapped[str | None] = mapped_column(Text)
    geom = mapped_column(Geometry("POINT", srid=SRID))

    municipality: Mapped[Municipality] = relationship(back_populates="facilities")
    emissions: Mapped[list["FacilityEmission"]] = relationship(back_populates="facility")


class FacilityEmission(Base):
    __tablename__ = "facility_emission"

    facility_id: Mapped[int] = mapped_column(ForeignKey("facility.id"), primary_key=True)
    pollutant_code: Mapped[str] = mapped_column(ForeignKey("pollutant.code"), primary_key=True)
    year: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    amount_kg: Mapped[Decimal] = mapped_column(Numeric(18, 3))
    method: Mapped[str | None] = mapped_column(
        String(1),
        comment="M measured, C calculated, E estimated; the Basque register does not publish it",
    )

    facility: Mapped[Facility] = relationship(back_populates="emissions")
    pollutant: Mapped[Pollutant] = relationship()


class InventoryEmission(Base):
    """Region-wide (CAPV) inventory total per pollutant, sector and year."""

    __tablename__ = "inventory_emission"

    pollutant_code: Mapped[str] = mapped_column(ForeignKey("pollutant.code"), primary_key=True)
    activity_sector_id: Mapped[int] = mapped_column(
        ForeignKey("activity_sector.id"), primary_key=True
    )
    year: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    value: Mapped[Decimal] = mapped_column(Numeric(18, 3))
    unit: Mapped[str] = mapped_column(String(20), comment="as published, e.g. t or kt CO2-eq")

    pollutant: Mapped[Pollutant] = relationship()
    activity_sector: Mapped[ActivitySector] = relationship()


# Concentrations (µg/m3, measured).


class Station(Base):
    """Station of the Basque air quality network."""

    __tablename__ = "station"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    municipality_code: Mapped[str] = mapped_column(ForeignKey("municipality.ine_code"), index=True)
    code: Mapped[str] = mapped_column(
        String(20), unique=True, comment="id of the station in the air quality network"
    )
    name: Mapped[str] = mapped_column(String(200))
    area_type: Mapped[str | None] = mapped_column(String(50), comment="urban, suburban, rural...")
    geom = mapped_column(Geometry("POINT", srid=SRID))
    # Set by the worker from what the station sends (see measurements/parse.py).
    meteo_only: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        comment="it only sends the weather, never a pollutant",
    )

    municipality: Mapped[Municipality] = relationship(back_populates="stations")
    measurements: Mapped[list["Measurement"]] = relationship(back_populates="station")


class Measurement(Base):
    """A measured concentration. The unit is stored with each value, as the source publishes it
    (CO in mg/m3, the others in µg/m3), and the averaging period is part of the key: the network
    gives the hourly value of CO and O3 and also their 8-hour running mean."""

    __tablename__ = "measurement"
    # The time is asked on its own (the latest values, a year): a BRIN index is tiny and enough,
    # because the rows are written in the order of their time (migration 0005).
    __table_args__ = (Index("ix_measurement_ts_brin", "ts", postgresql_using="brin"),)

    station_id: Mapped[int] = mapped_column(ForeignKey("station.id"), primary_key=True)
    pollutant_code: Mapped[str] = mapped_column(ForeignKey("pollutant.code"), primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True, comment="UTC")
    averaging_period: Mapped[str] = mapped_column(
        String(10), primary_key=True, comment="1h: the hourly value; 8h: running mean of 8 hours"
    )
    value: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    unit: Mapped[str] = mapped_column(String(20), comment="as published: µg/m3, mg/m3...")

    station: Mapped[Station] = relationship(back_populates="measurements")
    pollutant: Mapped[Pollutant] = relationship()


# Ingestion log: one row per run of the worker, for each source.


class IngestionRun(Base):
    __tablename__ = "ingestion_run"
    __table_args__ = (
        CheckConstraint(
            "status IN ('running', 'succeeded', 'failed')", name="ingestion_run_status"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(50), index=True, comment="eprtr_air, stations...")
    status: Mapped[str] = mapped_column(String(20), default="running")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_url: Mapped[str | None] = mapped_column(Text)
    file_hash: Mapped[str | None] = mapped_column(String(64), comment="SHA-256 of the file")
    rows_read: Mapped[int] = mapped_column(Integer, default=0, comment="rows in the file")
    rows_loaded: Mapped[int] = mapped_column(Integer, default=0, comment="rows written to core")
    rows_rejected: Mapped[int] = mapped_column(
        Integer, default=0, comment="rows left out; each one is logged with its reason"
    )
    error: Mapped[str | None] = mapped_column(Text)


class SourceUpdate(Base):
    """The date of the last update of an edition of a source, as its catalog page says. The legal
    notice of Open Data Euskadi asks to mention it with the data."""

    __tablename__ = "source_update"

    source: Mapped[str] = mapped_column(
        String(50), primary_key=True, comment="eprtr_air, inventory"
    )
    edition: Mapped[int] = mapped_column(SmallInteger, primary_key=True, comment="the year")
    updated_on: Mapped[date] = mapped_column(Date)


class AppUser(Base):
    """An account of the site: a name and a password. Only an admin (``is_admin``) can open
    Grafana. It lives in the schema ``auth``, apart from the data: the services that answer the
    public cannot read it."""

    __tablename__ = "app_user"
    __table_args__ = (
        # Grafana does not tell "User1" from "user1": names are kept in lower case only.
        CheckConstraint("username = lower(username)", name="app_user_username_lower_case"),
        {"schema": AUTH_SCHEMA},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    # A bcrypt hash, never the password. Google accounts have none.
    hashed_password: Mapped[str | None] = mapped_column(String(255))
    google_sub: Mapped[str | None] = mapped_column(String(255), unique=True)
    # Only to show who an account is in the list of accounts: never used to log in.
    email: Mapped[str | None] = mapped_column(String(255))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
