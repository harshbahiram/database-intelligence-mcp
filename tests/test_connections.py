import pytest

from database_mcp.config import Settings
from database_mcp.database.connections import get_active_connections


def connections(pool, **overrides):
    arguments = {
        "pool": pool,
        "settings": Settings(),
        **overrides,
    }

    return get_active_connections(**arguments)


def test_database_name(pool):
    result = connections(pool)

    assert result["database"] == Settings().db_name


def test_connection_summary(pool):
    result = connections(pool)

    assert result["summary"]["total_connections"] >= 0


def test_connection_distribution(pool):
    result = connections(pool)

    summary = result["summary"]

    assert sum(
        summary["state_distribution"].values()
    ) == summary["total_connections"]


def test_idle_session_detection(pool):
    with pool.connection() as conn:
        conn.execute("SELECT 1")
        conn.commit()

        pid = conn.info.backend_pid

        result = connections(pool)

        session = next(
            item for item in result["connections"]
            if item["pid"] == pid
        )

        assert session["state"] == "idle"


def test_idle_transaction_detection(pool):
    with pool.connection() as conn:
        with conn.transaction():
            conn.execute("SELECT 1")

            pid = conn.info.backend_pid

            result = connections(pool)

            session = next(
                item for item in result["connections"]
                if item["pid"] == pid
            )

            assert session["state"] == "idle in transaction"


def test_idle_state_filter(pool):
    result = connections(pool, state="idle")

    assert all(
        item["state"] == "idle"
        for item in result["connections"]
    )


def test_active_state_filter(pool):
    result = connections(pool, state="active")

    assert all(
        item["state"] == "active"
        for item in result["connections"]
    )


def test_unknown_state_filter(pool):
    result = connections(pool, state="unknown")

    assert all(
        item["state"] is None
        for item in result["connections"]
    )


def test_invalid_state(pool):
    with pytest.raises(ValueError):
        connections(pool, state="invalid")


def test_state_injection(pool):
    with pytest.raises(ValueError):
        connections(
            pool,
            state="idle'; DROP TABLE customers; --",
        )


def test_result_limit(pool):
    result = connections(pool, limit=1)

    assert result["returned_connections"] <= 1


def test_truncation_consistency(pool):
    result = connections(pool, limit=1)

    assert result["truncated"] == (
        result["matched_connections"] > 1
    )


@pytest.mark.parametrize("limit", [0, -1, 10001])
def test_invalid_limit(pool, limit):
    with pytest.raises(ValueError):
        connections(pool, limit=limit)


@pytest.mark.parametrize(
    "threshold",
    [
        "long_query_seconds",
        "long_transaction_seconds",
        "idle_transaction_seconds",
    ],
)
def test_invalid_threshold(pool, threshold):
    with pytest.raises(ValueError):
        connections(pool, **{threshold: 0})


def test_excessive_threshold(pool):
    with pytest.raises(ValueError):
        connections(pool, long_query_seconds=86401)


def test_custom_thresholds(pool):
    result = connections(
        pool,
        long_query_seconds=30,
        long_transaction_seconds=120,
        idle_transaction_seconds=20,
    )

    assert result["thresholds"] == {
        "long_query_seconds": 30,
        "long_transaction_seconds": 120,
        "idle_transaction_seconds": 20,
    }


def test_connection_duration(pool):
    result = connections(pool)

    for session in result["connections"]:
        duration = session["connection_duration_seconds"]

        assert duration is None or duration >= 0


def test_no_sensitive_query_details(pool):
    result = connections(pool)

    for session in result["connections"]:
        assert "query" not in session
        assert "client_addr" not in session
        assert "password" not in session


def test_findings_consistency(pool):
    result = connections(pool)

    assert result["finding_count"] >= len(
        result["findings"]
    )


def test_connection_recovery(pool):
    with pytest.raises(ValueError):
        connections(pool, state="invalid")

    assert connections(pool)["database"]