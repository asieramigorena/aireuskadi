"""The newest edition of a source that publishes one file a year, with the year in its address."""

from collections.abc import Callable

LOOKBACK = 4  # how many years back to look for the newest edition


def newest_edition(exists: Callable[[int], bool], this_year: int) -> int | None:
    """The newest edition that has been published, or None if there is none in the last years."""
    for year in range(this_year, this_year - LOOKBACK - 1, -1):
        if exists(year):
            return year
    return None
