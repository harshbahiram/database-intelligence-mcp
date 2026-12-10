import re
from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True)
class FixtureTarget:
    name: str
    port: int
    password: str = field(repr=False)
    marker: str = field(repr=False)

    @classmethod
    def from_env(cls, env: Mapping[str, str]):
        if env.get("APP_ENV", "").strip().lower() == "production":
            raise ValueError("Refusing production configuration.")
        run = env.get("MCP_TEST_RUN", "")
        marker = env.get("MCP_TEST_MARKER", "")
        port = env.get("MCP_TEST_PORT", "")
        password = env.get("MCP_TEST_PASSWORD", "")
        if not (
            re.fullmatch("[0-9a-f]{32}", run)
            and re.fullmatch("[0-9a-f]{32}", marker)
            and re.fullmatch("[0-9]{1,5}", port)
            and 1024 <= int(port) <= 65535
            and int(port) not in (5432, 5433)
            and password.strip()
        ):
            raise ValueError("Use python scripts/run_tests.py to provision a disposable database.")
        return cls(f"mcp_test_{run}", int(port), password, marker)

    def verify(self, conn):
        # A DB comment is cluster-local, admin-owned, and adds no objects to discovery.
        with conn.transaction():
            row = conn.execute("""
                SELECT current_database() AS database, session_user AS role,
                       pg_catalog.shobj_description(oid, 'pg_database') AS marker
                FROM pg_catalog.pg_database WHERE datname = current_database()
            """).fetchone()
        if row != {"database": self.name, "role": "mcp_reader", "marker": self.marker}:
            raise ValueError("Disposable database identity check failed.")
