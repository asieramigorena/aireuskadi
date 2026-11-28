"""One run of the inventory loader: download the three files, validate, load and record the run."""

import hashlib
from collections.abc import Callable

from aireuskadi_db import IngestionRun
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from ingestion_worker.common.catalog import keep_update
from ingestion_worker.common.download import download, url_exists
from ingestion_worker.common.pollutants import seed_pollutants
from ingestion_worker.common.runs import track_run
from ingestion_worker.inventory.load import load_inventory
from ingestion_worker.inventory.parse import parse_inventory

SOURCE = "inventory"
# The year of the edition is in the folder and, with two digits, in the name: 2024 -> ..._90a24_.
URL = (
    "https://opendata.euskadi.eus/contenidos/estadistica/amb_ca_eca_{year}/opendata/es_tablas/"
    "{name}_90a{short}_es.xlsx"
)
FILES = ("1_ECA_CAPV", "2_ECA_SNAP", "3_ECA_NFR")  # 4_UE_ECA is not used: it is about countries
# The catalog page of the edition, with the date of its last update.
CATALOG_URL = (
    "https://opendata.euskadi.eus/catalogo/-/estadistica/tablas-estadisticas-inventario-de-"
    "emisiones-de-contaminantes-a-la-atmosfera-de-la-c-a-del-pais-vasco-1990-{year}/"
)


def file_url(name: str, year: int) -> str:
    return URL.format(year=year, name=name, short=f"{year % 100:02d}")


def edition_exists(year: int) -> bool:
    """Whether the edition has been published (a HEAD request to its first file)."""
    return url_exists(file_url("1_ECA_CAPV", year))


def run_inventory(engine: Engine, year: int, fetch: Callable[[str], bytes] = download) -> None:
    """Loads the edition `year` (once a month the job loads it again: a few thousand rows)."""

    def work(session: Session, run: IngestionRun) -> None:
        files = [fetch(file_url(name, year)) for name in FILES]
        rows = parse_inventory(*files, edition=year)
        seed_pollutants(session)
        load_inventory(session, rows)
        run.rows_read = run.rows_loaded = len(rows)
        run.rows_rejected = 0
        run.file_hash = hashlib.sha256(b"".join(files)).hexdigest()
        keep_update(session, SOURCE, year, CATALOG_URL.format(year=year), fetch)

    track_run(engine, SOURCE, file_url("*", year), work)
