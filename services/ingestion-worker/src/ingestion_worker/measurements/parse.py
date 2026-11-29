"""Hourly measurements of the Basque air quality network (api.euskadi.eus/air-quality)."""

import csv
import json
import math
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib import resources

from ingestion_worker.common.runs import log_rejected


@dataclass(frozen=True)
class MeasurementRecord:
    station_code: str
    pollutant_code: str
    averaging_period: str  # 1h: the hourly value; 8h: running mean of 8 hours
    ts: datetime  # UTC
    value: float
    unit: str  # as published: µg/m3, mg/m3...


# Weather, not pollutants.
NOT_POLLUTANTS = frozenset({"D.vien", "H", "P", "R", "R.UVA", "Tº", "V.vien", "Precipitación"})
# What the API says about a value that was not measured; its value is a 0 that means nothing.
NO_DATA = "Sin datos"


@dataclass
class MeasurementsResult:
    accepted: list[MeasurementRecord] = field(default_factory=list)
    rejected: int = 0
    hours: int = 0  # hours in the answer, measured or not
    # Station code -> True if everything it sent is the weather (it measures no pollutant).
    meteo_only: dict[str, bool] = field(default_factory=dict)

    @property
    def rows_read(self) -> int:
        """The values that were tried: the ones that are not data do not count."""
        return len(self.accepted) + self.rejected


def _names() -> dict[str, tuple[str, str]]:
    """API name -> (pollutant code, averaging period), from data/api_names.csv."""
    text = (
        resources.files("ingestion_worker.measurements")
        .joinpath("data/api_names.csv")
        .read_text("utf-8")
    )
    return {
        row["api_name"]: (row["pollutant_code"], row["averaging_period"])
        for row in csv.DictReader(text.splitlines())
    }


def _value(measurement: dict) -> float | None:
    """The value as a number, or None if it is not one (float() also takes "NaN" and "inf")."""
    try:
        value = float(measurement.get("value"))
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _problem(measurement: dict, names: dict) -> str | None:
    """Why the value cannot be loaded, or None if it can."""
    if measurement.get("name") not in names:
        return f"pollutant name {measurement.get('name')!r} is not known"
    if _value(measurement) is None:
        return "value is not a number"
    if not measurement.get("unit"):
        return "unit is missing"
    return None


def parse_measurements(text: str) -> MeasurementsResult:
    names = _names()
    result = MeasurementsResult()
    document = json.loads(text)
    # The whole answer must be a list of hours, each with its date and its stations. If not, the
    # API changed and nothing of it is loaded (a value without its unit is only that row: below).
    if not isinstance(document, list) or not all(
        isinstance(hour, dict) and "date" in hour and "station" in hour for hour in document
    ):
        raise ValueError("the measurements answer changed: it is not a list of hours")
    result.hours = len(document)
    for hour in document:
        ts = datetime.fromisoformat(hour["date"]).astimezone(UTC)
        for station in hour["station"]:
            code = station["id"]
            # Every hour counts, placeholders too: a pollutant in any of them is enough.
            sent = {measurement.get("name") for measurement in station["measurements"]}
            if sent:
                result.meteo_only[code] = (
                    result.meteo_only.get(code, True) and sent <= NOT_POLLUTANTS
                )
            # The hours that have not been measured yet come as zeros, without this qualification.
            if "airQualityStation" not in station:
                continue
            for measurement in station["measurements"]:
                name = measurement.get("name")
                if name in NOT_POLLUTANTS or measurement.get("airquality") == NO_DATA:
                    continue  # not data: it is neither loaded nor rejected
                reason = _problem(measurement, names)
                if reason:
                    result.rejected += 1
                    # `name` is a reserved attribute of a log record: pollutant_name.
                    log_rejected(
                        "measurements", reason, station=code, ts=ts.isoformat(), pollutant_name=name
                    )
                    continue
                pollutant, averaging = names[name]
                value = _value(measurement)
                result.accepted.append(
                    MeasurementRecord(code, pollutant, averaging, ts, value, measurement["unit"])
                )
    return result
