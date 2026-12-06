from collections.abc import Iterator

import pytest
from psycopg_pool import ConnectionPool

from database_mcp.config import Settings
from database_mcp.database.connection import create_pool


@pytest.fixture(scope="session")
def pool() -> Iterator[ConnectionPool]:
    with create_pool(Settings()) as connection_pool:
        connection_pool.wait(timeout=5)
        yield connection_pool
