"""Stations of the Basque air quality network (api.euskadi.eus/air-quality/stations)."""

import json
from dataclasses import dataclass

from ingestion_worker.common.runs import log_rejected


@dataclass(frozen=True)
class StationRecord:
    code: str  # id in the network
    name: str
    municipality_code: str  # INE code: countyId + municipalityId
    longitude: float
    latitude: float


def _problem(properties: dict, geometry: dict | None) -> str | None:
    """Why the station cannot be loaded, or None if it can."""
    location = properties.get("location") or {}
    if not properties.get("id"):
        return "id is missing"
    if not (location.get("countyId") and location.get("municipalityId")):
        return "municipality is missing (countyId + municipalityId)"
    if not geometry or len(geometry.get("coordinates") or []) != 2:
        return "position is missing"
    return None


def parse_stations(text: str) -> tuple[list[StationRecord], int]:
    """The stations that can be loaded and how many were rejected."""
    accepted = []
    rejected = 0
    document = json.loads(text)
    if not isinstance(document, dict) or "features" not in document:
        raise ValueError("the stations document has no `features`: the format of the API changed?")
    for feature in document["features"]:
        properties = feature["properties"]
        reason = _problem(properties, feature.get("geometry"))
        if reason:
            rejected += 1
            log_rejected("stations", reason, station=properties.get("id") or "")
            continue
        location = properties["location"]
        longitude, latitude = feature["geometry"]["coordinates"]
        accepted.append(
            StationRecord(
                properties["id"],
                properties["name"],
                location["countyId"] + location["municipalityId"],
                longitude,
                latitude,
            )
        )
    return accepted, rejected
