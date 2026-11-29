"""Places each emission in the municipality whose boundary contains its point."""

from dataclasses import dataclass

import geopandas as gpd

from ingestion_worker.common.runs import log_rejected
from ingestion_worker.eprtr.parse import Emission


@dataclass(frozen=True)
class LocatedEmission:
    emission: Emission
    ine_code: str
    longitude: float
    latitude: float


def locate(
    emissions: list[Emission], municipalities: gpd.GeoDataFrame
) -> tuple[list[LocatedEmission], int]:
    """The located emissions and how many were rejected. Municipalities need the columns
    `ine_code` and `geometry`, both in EPSG:25830."""
    if municipalities.empty:
        # Otherwise every row would be rejected as "outside" and the run would look successful.
        raise ValueError("there are no municipalities: load the boundaries first")
    points = gpd.GeoDataFrame(
        {"position": range(len(emissions))},
        geometry=gpd.points_from_xy([e.x for e in emissions], [e.y for e in emissions]),
        crs=municipalities.crs,
    )
    # `intersects` keeps points on a boundary; such a point matches two municipalities, so keep
    # the lowest INE code to give the same answer every time.
    joined = points.sjoin(municipalities[["ine_code", "geometry"]], predicate="intersects")
    joined = joined.sort_values(["position", "ine_code"]).drop_duplicates("position")
    degrees = joined.geometry.to_crs("EPSG:4326")
    located = []
    found = set()
    for position, ine_code, point in zip(
        joined["position"], joined["ine_code"], degrees, strict=True
    ):
        located.append(LocatedEmission(emissions[position], ine_code, point.x, point.y))
        found.add(position)
    rejected = 0
    for position, emission in enumerate(emissions):
        if position in found:
            continue
        rejected += 1
        log_rejected(
            "eprtr_air",
            "point is outside every municipality",
            row_number=emission.row_number,
            nima=emission.nima,
        )
    return located, rejected
