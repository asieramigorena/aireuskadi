"""GET /inventory: the yearly emissions of the whole Basque Country by sector, from the inventory
of the Basque Government (1990 to the last edition). There is no municipality in it."""

from datetime import date
from typing import Annotated, Literal

from aireuskadi_db import ActivitySector, InventoryEmission, SourceUpdate
from aireuskadi_http import INVALID_REQUEST, NOT_FOUND
from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from starlette.exceptions import HTTPException as StarletteHTTPException

from emissions_service.database import SessionDep
from emissions_service.validation import PollutantParam

router = APIRouter()

ATTRIBUTION = (
    "Eusko Jaurlaritza / Gobierno Vasco: Inventario de emisiones a la atmósfera de la "
    "C.A. de Euskadi (Open Data Euskadi, CC BY 4.0)"
)
# SNAP and NFR are two ways of splitting the same total into sectors; TOTAL is a pollutant that
# is only published as a total (methane).
Classification = Literal["SNAP", "NFR", "TOTAL"]


class SectorOut(BaseModel):
    code: str
    name: str


class InventoryPointOut(BaseModel):
    sector: SectorOut
    year: int
    value: float


class InventoryOut(BaseModel):
    attribution: str
    # The last update of the edition, which the legal notice of Open Data Euskadi asks to mention;
    # null while its catalog page has not been read.
    updated_on: date | None
    pollutant: str
    unit: str
    classification: str
    series: list[InventoryPointOut]


@router.get("/inventory", responses={**INVALID_REQUEST, **NOT_FOUND})
def inventory(
    session: SessionDep,
    pollutant: PollutantParam,
    classification: Classification = "SNAP",
    sector: Annotated[str | None, Query(max_length=5, pattern=r"^[A-Z0-9]+$")] = None,
    # `from` is a word of Python: the parameters keep the names of the URL with an alias.
    start: Annotated[int | None, Query(alias="from", ge=1990, le=2100)] = None,
    end: Annotated[int | None, Query(alias="to", ge=1990, le=2100)] = None,
) -> InventoryOut:
    query = (
        select(
            ActivitySector.code,
            ActivitySector.name,
            InventoryEmission.year,
            InventoryEmission.value,
            InventoryEmission.unit,
        )
        .join(ActivitySector)
        .where(
            InventoryEmission.pollutant_code == pollutant,
            ActivitySector.classification == classification,
        )
        .order_by(ActivitySector.code, InventoryEmission.year)
    )
    if sector is not None:
        query = query.where(ActivitySector.code == sector)
    if start is not None:
        query = query.where(InventoryEmission.year >= start)
    if end is not None:
        query = query.where(InventoryEmission.year <= end)
    rows = session.execute(query).all()
    if not rows:
        raise StarletteHTTPException(404, "No inventory data for this selection.")
    # The edition that is loaded is the last year of the pollutant (the edition 1990-2024 ends in
    # 2024), whatever years were asked for.
    edition = select(func.max(InventoryEmission.year)).where(
        InventoryEmission.pollutant_code == pollutant
    )
    updated_on = session.scalar(
        select(SourceUpdate.updated_on).where(
            SourceUpdate.source == "inventory", SourceUpdate.edition == edition.scalar_subquery()
        )
    )
    return InventoryOut(
        attribution=ATTRIBUTION,
        updated_on=updated_on,
        pollutant=pollutant,
        unit=rows[0].unit,
        classification=classification,
        series=[
            InventoryPointOut(
                sector=SectorOut(code=r.code, name=r.name), year=r.year, value=r.value
            )
            for r in rows
        ],
    )
