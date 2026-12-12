import asyncio
import logging
from threading import Event
from time import monotonic
from unittest.mock import MagicMock

import pytest
from mcp.shared.memory import create_connected_server_and_client_session
from psycopg import connect, errors
from psycopg.rows import dict_row
from pydantic import AnyUrl, ValidationError

from database_mcp.analyzers.connections import connection_page
from database_mcp.analyzers.locks import lock_page
from database_mcp.config import Settings
from database_mcp.contracts import required_row
from database_mcp.database.audit import generate_audit_report
from database_mcp.database.connection import verify_reader
from database_mcp.database.performance import explain_query
from database_mcp.database.profiling import profile_column
from database_mcp.database.query import execute_query, preview_table
from database_mcp.database.schema import describe_table, list_schemas
from database_mcp.database.table_overview import get_table_overview
from database_mcp.resources.schema import schema_details
from database_mcp.security.errors import ResponseBudgetExceeded, get_safe_error_message
from database_mcp.security.runtime import (
    RequestGate,
    deadline,
    payload_size,
    remaining_ms,
)
from database_mcp.security.sql_validator import QueryValidationError, validate_sql
from database_mcp.server import lifespan, mcp


async def test_all_tools_publish_object_schemas():
    tools = await mcp.list_tools()
    assert len(tools) == 28
    assert all(tool.outputSchema and tool.outputSchema["type"] == "object" for tool in tools)
    outputs = {tool.name: tool.outputSchema for tool in tools}
    for name, key in (
        ("preview_table", "rows"),
        ("execute_query", "truncated"),
        ("describe_table", "constraints"),
        ("explain_query", "plan"),
        ("generate_audit_report", "sections"),
    ):
        assert key in outputs[name]["required"]


@pytest.mark.usefixtures("fixture_target")
async def test_status_remains_responsive_while_database_worker_is_busy(monkeypatch):
    started, release = Event(), Event()

    def slow_check(pool):
        started.set()
        return {"released": release.wait(5)}

    monkeypatch.setattr("database_mcp.server.check_connection", slow_check)
    monkeypatch.setenv("MAX_IN_FLIGHT", "1")
    async with create_connected_server_and_client_session(mcp) as client:
        pending = asyncio.create_task(client.call_tool("test_connection", {}))
        try:
            assert await asyncio.to_thread(started.wait, 2)
            status = await asyncio.wait_for(client.call_tool("server_status", {}), 2)
            assert status.structuredContent["status"] == "running"
            busy = await client.call_tool("list_schemas", {})
            assert busy.isError and "in progress" in str(busy.content)
        finally:
            release.set()
            result = await pending
        assert result.structuredContent == {"released": True}
        assert not (await client.call_tool("list_schemas", {})).isError


@pytest.mark.parametrize(
    "query",
    [
        "select * from pg_roles",
        "select * from pg_stat_activity",
        "with x as (select * from pg_tables) select * from x",
        "select 1::regclass",
        "select cast(1 as pg_catalog.regclass)",
        "select 1::oid",
    ],
)
def test_system_metadata_policy(query):
    with pytest.raises(QueryValidationError):
        validate_sql(query)


def test_cte_scope():
    validate_sql("with pg_local as (select 1 as x) select x from pg_local")
    with pytest.raises(QueryValidationError):
        validate_sql(
            "with x as (with pg_local as (select 1) select * from pg_local) select * from pg_local"
        )


@pytest.mark.parametrize("present", [False, True])
def test_unreadable_or_empty_certificate(tmp_path, present):
    path = tmp_path / "ca.pem"
    if present:
        path.touch()
    with pytest.raises(ValidationError, match="certificate"):
        Settings(app_env="production", db_sslmode="verify-full", db_sslrootcert=str(path))


def test_reader_grants(pool):
    with pool.connection() as conn:
        verify_reader(conn)


@pytest.mark.parametrize("role", ["fixture_member", "fixture_writer"])
def test_reader_rejects_indirect_and_column_write_grants(fixture_target, role):
    target = fixture_target
    with connect(
        host="127.0.0.1",
        port=target.port,
        dbname=target.name,
        user=role,
        password=target.password,
        row_factory=dict_row,
    ) as conn:
        assert conn.info.dbname == target.name
        with pytest.raises(RuntimeError, match="unprivileged"):
            verify_reader(conn)


def test_partition_and_literal_schema_prefix(pool):
    assert {"schema_name": "pgsales"} in list_schemas(pool)
    objects = schema_details(pool, "pgsales")["objects"]
    assert any(
        item["object_type"] == "partitioned_table" and item["uri"].endswith("/events")
        for item in objects
    )
    assert get_table_overview(pool, "events", "pgsales")["statistics"]["table"] == "events"
    assert describe_table(pool, "accounts", "security_test")["constraints"] == []


def test_wide_values_rejected_and_connection_reusable(pool):
    settings = Settings(field_max_bytes=128)
    for operation in (
        lambda: preview_table(pool, settings, "events", "pgsales", 1),
        lambda: execute_query(pool, settings, "select body from pgsales.events"),
        lambda: profile_column(
            pool, settings, "events", "body", "pgsales", include_top_values=True
        ),
    ):
        with pytest.raises(ResponseBudgetExceeded):
            operation()
    assert execute_query(pool, settings, "select 1 as ok")["row_count"] == 1


def test_row_set_and_plan_budgets(pool):
    settings = Settings(response_max_bytes=256)
    with pytest.raises(ResponseBudgetExceeded):
        execute_query(pool, settings, "select '" + "a" * 80 + "' as sample from customers")
    with pytest.raises(errors.ProgramLimitExceeded) as error:
        explain_query(
            pool, settings, "select * from orders join customers on orders.customer_id=customers.id"
        )
    assert "byte budget" in get_safe_error_message(error.value)


def test_json_byte_accounting():
    settings = Settings(field_max_bytes=8, response_max_bytes=256)
    assert payload_size(["a", {"b": 1}], settings) == len(b'["a",{"b":1}]')
    for value in ["a" * 9, "\u20ac" * 3, ["abc"] * 64]:
        with pytest.raises(ResponseBudgetExceeded):
            payload_size(value, settings)
    cursor = MagicMock()
    cursor.fetchone.return_value = None
    with pytest.raises(RuntimeError, match="Missing database result"):
        required_row(cursor)


async def test_capacity_remains_reserved_until_cancelled_worker_finishes():
    started, release = Event(), Event()
    gate = RequestGate(Settings(max_in_flight=1, requests_per_minute=2))

    def work():
        started.set()
        release.wait(5)
        return {}

    task = asyncio.create_task(gate.run(work))
    try:
        assert await asyncio.to_thread(started.wait, 2)
        with pytest.raises(RuntimeError, match="in progress"):
            await gate.run(dict)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        with pytest.raises(RuntimeError, match="in progress"):
            await gate.run(dict)
    finally:
        release.set()
        await asyncio.gather(*gate.active)
    assert await gate.run(dict) == {}
    with pytest.raises(RuntimeError, match="rate limit"):
        await gate.run(dict)
    gate.arrivals[0] -= 61
    assert await gate.run(dict) == {}


async def test_deadline_covers_worker_and_future_statements(pool):
    gate = RequestGate(Settings(request_timeout_seconds=1))

    def work():
        with pool.connection() as conn:
            ms = conn.execute(
                "select setting::int as ms from pg_settings where name = 'statement_timeout'"
            ).fetchone()["ms"]
            assert 0 < ms <= 1000
            Event().wait(1.1)
            conn.execute("select 1")

    with pytest.raises(RuntimeError, match="deadline"):
        await gate.run(work)
    await asyncio.gather(*gate.active, return_exceptions=True)
    token = deadline.set((monotonic() - 1, 5000))
    try:
        with pytest.raises(TimeoutError):
            remaining_ms()
        assert "deadline" in get_safe_error_message(TimeoutError())
    finally:
        deadline.reset(token)


@pytest.mark.usefixtures("fixture_target")
async def test_safe_protocol_errors(monkeypatch, caplog):
    marker = "synthetic-private-detail"

    def fail(*args, **kwargs):
        raise RuntimeError(marker)

    for target in (
        "server.check_connection",
        "database.schema.get_relationships",
        "resources.database.get_database_overview",
        "resources.schema.discover_schemas",
        "resources.schema.get_schema_overview",
        "resources.table.get_table_overview",
    ):
        monkeypatch.setattr("database_mcp." + target, fail)
    async with create_connected_server_and_client_session(mcp) as client:
        for tool in ("test_connection", "get_relationships"):
            result = await client.call_tool(tool, {})
            assert result.isError and marker not in str(result)
        for uri in (
            "database://overview",
            "database://schemas",
            "database://schemas/public",
            "database://schemas/public/tables/customers",
        ):
            with pytest.raises(Exception, match="unexpected internal error") as error:
                await client.read_resource(AnyUrl(uri))
            assert marker not in str(error.value)
    assert marker not in caplog.text


async def test_startup_redacts_pool_logs_and_errors(caplog, monkeypatch):
    def fail(settings):
        logging.getLogger("psycopg.pool").warning("synthetic-private-detail")
        raise RuntimeError("synthetic-private-detail")

    monkeypatch.setattr("database_mcp.server.create_pool", fail)
    with pytest.raises(RuntimeError, match="startup failed") as error:
        async with lifespan(mcp):
            pytest.fail("failed startup yielded a pool")
    assert "synthetic-private-detail" not in caplog.text + str(error.value)


def test_audit_shares_relationships_and_validates_table_mapping(pool, monkeypatch):
    from database_mcp.database import audit

    original = audit.get_relationships
    spy = MagicMock(wraps=original)
    monkeypatch.setattr(audit, "get_relationships", spy)
    generate_audit_report(
        pool, Settings(), sections=["schema", "diagram", "performance", "data_quality"]
    )
    spy.assert_called_once()
    with pytest.raises(ValueError, match="Unknown audit tables"):
        generate_audit_report(
            pool, Settings(), sections=["data_quality"], unique_columns_by_table={"missing": ["id"]}
        )


def test_monitor_totals_survive_pagination():
    locks = [
        {
            "pid": pid,
            "lock_type": "relation",
            "mode": "ShareLock",
            "granted": granted,
            "wait_duration_seconds": 12,
        }
        for pid, granted in [(1, False), (None, False), (2, True)]
    ]
    page = lock_page(locks, True, 10, 1)
    assert page["summary"]["waiting_sessions"] == 1
    assert page["matched_locks"] == page["finding_count"] == 2
    assert len(page["locks"]) == len(page["findings"]) == 1
    session = {
        "pid": 1,
        "username": "reader",
        "state": "idle",
        "query_duration_seconds": None,
        "transaction_duration_seconds": None,
        "state_duration_seconds": None,
        "wait_event_type": None,
    }
    page = connection_page([session, session, {**session, "state": "active"}], "idle", 1, {})
    assert page["matched_connections"] == 2 and page["truncated"]
    assert page["summary"]["total_connections"] == 3


@pytest.mark.usefixtures("fixture_target")
async def test_mcp_wire_budget(monkeypatch):
    monkeypatch.setenv("RESPONSE_MAX_BYTES", "256")
    async with create_connected_server_and_client_session(mcp) as client:
        result = await client.call_tool(
            "execute_query", {"query": "select '" + "a" * 80 + "' as value"}
        )
        assert result.isError and "byte budget" in str(result)


async def test_resource_json_escaping_counts_against_budget():
    gate = RequestGate(Settings(response_max_bytes=256))
    with pytest.raises(RuntimeError, match="byte budget"):
        await gate.run(lambda: '"' * 100, resource=True)


def test_storage_findings_include_large_partition(pool):
    from database_mcp.database.storage import get_database_size

    data = get_database_size(pool, Settings(), schema="pgsales", limit=1)
    assert data["largest_tables"][0]["table"] == "events_2026"
    assert data["finding_count"] >= 2 and data["findings_truncated"]


@pytest.mark.parametrize(
    "quality_status,expected", [("failed", "failed"), ("no_tables", "not_evaluated")]
)
def test_audit_preserves_observed_assessment_failure(pool, monkeypatch, quality_status, expected):
    monkeypatch.setattr(
        "database_mcp.database.audit.generate_data_quality_report",
        lambda *a, **kw: {"status": quality_status},
    )
    result = generate_audit_report(pool, Settings(), sections=["data_quality"])
    assert result["sections"]["data_quality"]["status"] == expected
    assert bool(result["errors"]) == (quality_status == "failed")


def test_schema_collection_fetches_relationships_when_called_independently(pool):
    from database_mcp.database.audit import collect_schema

    assert collect_schema(pool, "public", 1)["relationships_truncated"]


def test_oversized_lookahead_does_not_invalidate_page(pool):
    result = execute_query(
        pool,
        Settings(field_max_bytes=32),
        "select 'first' as value union all select body from pgsales.events",
        limit=1,
    )
    assert result["rows"] == [{"value": "first"}]
    assert result["truncated"]
