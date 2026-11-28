"""What the tests of the database share: an engine on the database of the tests."""

import os

import pytest
from aireuskadi_db import migrate
from sqlalchemy import create_engine


@pytest.fixture
def engine():
    """The database of the tests with every migration applied (the plugin `testing` points
    DATABASE_URL to it). Without DATABASE_URL the test is skipped."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL is not set")
    engine = create_engine(url)
    migrate(engine)
    yield engine
    engine.dispose()
