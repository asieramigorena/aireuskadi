"""run_eprtr against a real PostgreSQL + PostGIS. Skipped without DATABASE_URL.

A run commits, because the view can only be refreshed after the commit. The fixture deletes
what the tests write: the test municipality 99001 and its facilities, and the runs.
"""

import hashlib
from datetime import date

import pytest
from aireuskadi_db import IngestionRun, SourceUpdate
from fakes import CATALOG_PAGE, FILE, HEADER, csv_row
from ingestion_worker.eprtr.run import run_eprtr
from sqlalchemy import select, text
from sqlalchemy.orm import Session


def test_a_successful_run_loads_the_file_records_its_counts_and_refreshes_the_view(
    engine, boundaries
):
    urls = []

    def fetch(url):
        urls.append(url)
        return CATALOG_PAGE.encode() if "/catalogo/" in url else FILE

    run_eprtr(engine, 2023, fetch=fetch)

    expected = (
        "https://opendata.euskadi.eus/contenidos/ds_registros/e_prtr_euskadi_2023/opendata/"
        "aire_eprtr.csv"
    )
    catalog = (
        "https://opendata.euskadi.eus/catalogo/-/"
        "registro-de-emisiones-y-transferencias-de-contaminantes-del-2023-prtr/"
    )
    assert urls == [expected, catalog]
    with Session(engine) as session:
        run = session.scalars(select(IngestionRun).order_by(IngestionRun.id.desc())).first()
        assert (run.source, run.status, run.error) == ("eprtr_air", "succeeded", None)
        assert run.source_url == expected
        assert run.file_hash == hashlib.sha256(FILE).hexdigest()
        assert (run.rows_read, run.rows_loaded, run.rows_rejected) == (4, 1, 3)
        assert run.finished_at is not None
        declared_t = session.scalar(
            text(
                "SELECT declared_t FROM core.unit_indicator "
                "WHERE municipality_code = '99001' AND pollutant_code = 'NOX' AND year = 2023"
            )
        )
        assert float(declared_t) == 5.0  # 5000 kg
        # The date that the legal notice of Open Data Euskadi asks to mention.
        assert session.get(SourceUpdate, ("eprtr_air", 2023)).updated_on == date(2026, 9, 28)


def test_a_catalog_page_that_fails_does_not_stop_the_load_and_the_kept_date_stays(
    engine, boundaries
):
    with Session(engine) as session:
        session.add(SourceUpdate(source="eprtr_air", edition=2023, updated_on=date(2025, 1, 1)))
        session.commit()

    def fetch(url):
        if "/catalogo/" in url:
            raise RuntimeError("the catalog is down")
        return FILE

    run_eprtr(engine, 2023, fetch=fetch)

    assert last_run(engine).status == "succeeded"
    with Session(engine) as session:
        assert session.get(SourceUpdate, ("eprtr_air", 2023)).updated_on == date(2025, 1, 1)


def last_run(engine):
    with Session(engine) as session:
        return session.scalars(select(IngestionRun).order_by(IngestionRun.id.desc())).first()


def test_a_failed_download_marks_the_run_as_failed_loads_nothing_and_raises(engine, boundaries):
    def fetch(url):
        raise RuntimeError("the server is down")

    with pytest.raises(RuntimeError, match="the server is down"):
        run_eprtr(engine, 2023, fetch=fetch)

    run = last_run(engine)
    assert (run.source, run.status) == ("eprtr_air", "failed")
    assert "the server is down" in run.error
    assert run.finished_at is not None
    assert (run.rows_read, run.rows_loaded, run.rows_rejected) == (0, 0, 0)
    with engine.connect() as conn:
        assert (
            conn.scalar(text("SELECT count(*) FROM core.facility WHERE nima LIKE 'T0000000%'")) == 0
        )


def test_if_the_database_refuses_a_row_halfway_nothing_of_the_file_stays(engine, boundaries):
    # 1e20 kg fits a float but not NUMERIC(18,3): the error comes after the facilities are
    # inserted, so this checks that they are rolled back with it.
    absurd = "\r\n".join(
        [
            HEADER,
            csv_row("T000000001", "500000.0", "4705000.0", "030402", "5000.0"),
            csv_row("T000000002", "500000.0", "4705000.0", "030402", "1e20"),
        ]
    ).encode("utf-8-sig")

    with pytest.raises(Exception, match="numeric"):
        run_eprtr(engine, 2023, fetch=lambda url: absurd)

    assert last_run(engine).status == "failed"
    with engine.connect() as conn:
        assert (
            conn.scalar(text("SELECT count(*) FROM core.facility WHERE nima LIKE 'T0000000%'")) == 0
        )
