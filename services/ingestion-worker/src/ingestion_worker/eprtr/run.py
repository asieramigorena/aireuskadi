"""One run of the E-PRTR loader: download, validate, locate, load and record the run."""

import hashlib
import logging
from collections.abc import Callable

from aireuskadi_db import IngestionRun
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from ingestion_worker.boundaries.layers import read_municipalities
from ingestion_worker.common.catalog import keep_update
from ingestion_worker.common.download import download
from ingestion_worker.common.pollutants import seed_pollutants
from ingestion_worker.common.runs import track_run
from ingestion_worker.common.view import refresh_unit_indicator
from ingestion_worker.eprtr.load import load_emissions
from ingestion_worker.eprtr.locate import locate
from ingestion_worker.eprtr.parse import parse_rows

log = logging.getLogger(__name__)

SOURCE = "eprtr_air"
URL = (
    "https://opendata.euskadi.eus/contenidos/ds_registros/e_prtr_euskadi_{year}/opendata/"
    "aire_eprtr.csv"
)
# The catalog page of the edition, with the date of its last update. Until 2020 the register was
# published as "Registro vasco de emisiones y fuentes contaminantes (EPER Euskadi / E-PRTR)".
CATALOG_URL = (
    "https://opendata.euskadi.eus/catalogo/-/"
    "registro-de-emisiones-y-transferencias-de-contaminantes-del-{year}-prtr/"
)
OLD_CATALOG_URL = (
    "https://opendata.euskadi.eus/catalogo/-/"
    "registro-vasco-de-emisiones-y-fuentes-contaminantes-del-{year}-eper-euskadi-e-prtr/"
)


def catalog_url(year: int) -> str:
    return (OLD_CATALOG_URL if year <= 2020 else CATALOG_URL).format(year=year)


def run_eprtr(engine: Engine, year: int, fetch: Callable[[str], bytes] = download) -> None:
    url = URL.format(year=year)

    def work(session: Session, run: IngestionRun) -> None:
        data = fetch(url)
        emissions, rejected_parsing = parse_rows(data.decode("utf-8-sig"))
        seed_pollutants(session)
        located, rejected_locating = locate(emissions, read_municipalities(session))
        rejected_loading = load_emissions(session, located)

        run.file_hash = hashlib.sha256(data).hexdigest()
        run.rows_read = len(emissions) + rejected_parsing
        run.rows_loaded = len(located) - rejected_loading
        run.rows_rejected = rejected_parsing + rejected_locating + rejected_loading
        keep_update(session, SOURCE, year, catalog_url(year), fetch)

    track_run(engine, SOURCE, url, work)

    refresh_unit_indicator(engine)


def read_update(engine: Engine, year: int, fetch: Callable[[str], bytes] = download) -> None:
    """Only the date of the last update of an edition that is loaded, from its catalog page,
    without loading its file again. If the page cannot be read, it is logged and nothing changes."""
    with Session(engine) as session, session.begin():
        keep_update(session, SOURCE, year, catalog_url(year), fetch)
