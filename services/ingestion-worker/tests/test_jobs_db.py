"""The jobs of the scheduler. Skipped without DATABASE_URL (see conftest.py).

The downloads are fakes; the database is the real one and `engine` (conftest.py) cleans up.
"""

import re
from datetime import UTC, date, datetime, timedelta

from aireuskadi_db import IngestionRun, SourceUpdate
from fakes import CATALOG_PAGE, FILE, fake_fetch, inventory_fetch, inventory_files
from ingestion_worker import jobs as jobs_module
from ingestion_worker.jobs import default_jobs
from ingestion_worker.scheduler import RunHistory
from sqlalchemy import select
from sqlalchemy.orm import Session

NOW = datetime(2026, 11, 2, 15, 0, tzinfo=UTC)


def job(jobs, source):
    return next(j for j in jobs if j.source == source)


def test_the_jobs_are_the_ones_of_the_issue_with_their_intervals_and_what_they_wait_for():
    jobs = default_jobs(engine=None)

    assert [(j.source, j.every, j.requires) for j in jobs] == [
        ("boundaries", timedelta(days=30), ()),
        ("eprtr_air", timedelta(days=30), ("boundaries",)),
        ("measurements", timedelta(hours=1), ("boundaries",)),
        ("inventory", timedelta(days=30), ()),
    ]


def test_the_measurements_job_reads_back_far_enough_to_cover_a_gap_after_a_stop(
    engine, boundaries, monkeypatch
):
    requested = []
    history = {"measurements": RunHistory(NOW - timedelta(hours=100), NOW - timedelta(hours=100))}
    monkeypatch.setattr(jobs_module, "read_history", lambda engine: history)
    jobs = default_jobs(engine, fetch=fake_fetch(requested), now=lambda: NOW)

    job(jobs, "measurements").run()

    start = re.search(r"/counties/01/from/(.+?)/to/", requested[1]).group(1)
    assert start == "2026-10-29T08:00"  # 103 hours before 15:00 on 2 November, from the hour


def test_the_eprtr_job_loads_the_year_it_has_and_the_next_one_if_the_register_published_it(
    engine, boundaries, monkeypatch
):
    requested = []

    def fetch(url):
        requested.append(url)
        return FILE if "e_prtr_euskadi" in url else b""

    # Published: 2023 and 2024. Loaded: 2023.
    monkeypatch.setattr(jobs_module, "url_exists", lambda url: "_2023/" in url or "_2024/" in url)
    monkeypatch.setattr(jobs_module, "latest_loaded_year", lambda session: 2023)
    jobs = default_jobs(engine, fetch=fetch, now=lambda: NOW)

    job(jobs, "eprtr_air").run()

    files = [u for u in requested if u.endswith("aire_eprtr.csv")]
    assert [re.search(r"e_prtr_euskadi_(\d+)", u).group(1) for u in files] == ["2023", "2024"]
    with Session(engine) as session:
        runs = session.scalars(
            select(IngestionRun).where(IngestionRun.source == "eprtr_air").order_by(IngestionRun.id)
        ).all()
        assert [r.status for r in runs[-2:]] == ["succeeded", "succeeded"]


def test_the_eprtr_job_reads_the_date_of_a_year_that_has_none_without_loading_it_again(
    engine, boundaries, monkeypatch
):
    # The date that the legal notice of Open Data Euskadi asks to mention: only the catalog page of
    # that year is read, its file is not loaded again.
    requested = []

    def fetch(url):
        requested.append(url)
        return CATALOG_PAGE.encode() if "/catalogo/" in url else FILE

    monkeypatch.setattr(jobs_module, "url_exists", lambda url: "_2023/" in url)
    monkeypatch.setattr(jobs_module, "latest_loaded_year", lambda session: 2023)
    monkeypatch.setattr(jobs_module, "years_without_date", lambda session: [2021])
    jobs = default_jobs(engine, fetch=fetch, now=lambda: NOW)

    job(jobs, "eprtr_air").run()

    files = [u for u in requested if u.endswith("aire_eprtr.csv")]
    assert [re.search(r"e_prtr_euskadi_(\d+)", u).group(1) for u in files] == ["2023"]
    with Session(engine) as session:
        assert session.get(SourceUpdate, ("eprtr_air", 2021)).updated_on == date(2026, 9, 28)


def inventory_runs(engine):
    with Session(engine) as session:
        query = select(IngestionRun).where(IngestionRun.source == "inventory")
        return session.scalars(query.order_by(IngestionRun.id)).all()


def test_the_inventory_job_loads_the_newest_edition(engine, monkeypatch):
    fetch = inventory_fetch(inventory_files(edition=2025), year=2025)
    monkeypatch.setattr(jobs_module, "edition_exists", lambda year: year == 2025)
    jobs = default_jobs(engine, fetch=fetch, now=lambda: NOW)

    job(jobs, "inventory").run()

    assert [(r.status, r.rows_loaded > 0) for r in inventory_runs(engine)] == [("succeeded", True)]


def test_the_inventory_job_does_nothing_while_no_edition_is_published(engine, monkeypatch):
    def fetch(url):
        raise AssertionError(f"nothing should be downloaded: {url}")

    monkeypatch.setattr(jobs_module, "edition_exists", lambda year: False)
    jobs = default_jobs(engine, fetch=fetch, now=lambda: NOW)

    job(jobs, "inventory").run()

    assert inventory_runs(engine) == []
