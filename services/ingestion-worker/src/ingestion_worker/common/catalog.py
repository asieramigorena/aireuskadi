"""The date of the last update of a dataset, as its catalog page in Open Data Euskadi says.

The legal notice of Open Data Euskadi asks to mention the date of the last update of the data: the
loaders keep it in core.source_update, and the map shows it with the credit of the source.
"""

import html
import logging
import re
from collections.abc import Callable
from datetime import date

from aireuskadi_db import SourceUpdate
from sqlalchemy.orm import Session

log = logging.getLogger(__name__)

# "." instead of the accented letter: the page is not UTF-8 and the letter can arrive broken.
_UPDATED = re.compile(r"Fecha de actualizaci.n\s*(\d{2})/(\d{2})/(\d{4})")
# A real page is about 180 KB: anything after the first megabyte is not parsed.
MAX_PAGE = 1_000_000


def updated_on(page: str) -> date | None:
    """The "Fecha de actualización" of the page, or None if it is not there or not a real date."""
    # Security fix by Claude (audit 2026-11-28): "<[^<>]*>" and not "<[^>]+>", which took minutes
    # on a page full of "<" without its ">".
    text = html.unescape(re.sub(r"<[^<>]*>", " ", page))
    match = _UPDATED.search(re.sub(r"\s+", " ", text))
    if match is None:
        return None
    day, month, year = (int(group) for group in match.groups())
    try:
        return date(year, month, day)
    except ValueError:
        return None


def keep_update(
    session: Session, source: str, edition: int, url: str, fetch: Callable[[str], bytes]
) -> None:
    """Reads the date of the catalog page `url` and keeps it for the edition. It is not essential to
    the load: if the page cannot be read or has no date, it is logged and the date that was kept
    stays."""
    try:
        updated = updated_on(fetch(url)[:MAX_PAGE].decode("utf-8", errors="replace"))
        reason = "the catalog page has no update date"
    except Exception as error:  # noqa: BLE001 - the date is not essential, whatever fails here
        updated, reason = None, str(error)
    if updated is None:
        log.warning("source update date not available", extra={"source": source, "reason": reason})
        return
    session.merge(SourceUpdate(source=source, edition=edition, updated_on=updated))
