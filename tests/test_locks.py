import pytest

from database_mcp.config import Settings
from database_mcp.database.locks import get_database_locks


def monitor_locks(pool, **overrides):
    arguments = {
        "pool": pool,
        "settings": Settings(),
        **overrides,
    }

    return get_database_locks(**arguments)


def test_database_name(pool):
    result = monitor_locks(pool)

    assert result["database"] == Settings().db_name


def test_lock_summary(pool):
    summary = monitor_locks(pool)["summary"]

    assert summary["total_locks"] >= 0


def test_lock_count_consistency(pool):
    summary = monitor_locks(pool)["summary"]

    assert summary["total_locks"] == (
        summary["granted_locks"]
        + summary["waiting_locks"]
    )


def test_lock_type_distribution(pool):
    summary = monitor_locks(pool)["summary"]

    assert sum(
        summary["lock_type_distribution"].values()
    ) == summary["total_locks"]


def test_lock_mode_distribution(pool):
    summary = monitor_locks(pool)["summary"]

    assert sum(
        summary["lock_mode_distribution"].values()
    ) == summary["total_locks"]


def test_granted_relation_lock(pool):
    with pool.connection() as conn:
        with conn.transaction():
            conn.execute(
                "SELECT COUNT(*) FROM public.customers"
            )

            pid = conn.info.backend_pid

            result = monitor_locks(pool, limit=1000)

            assert any(
                lock["pid"] == pid
                and lock["relation"] == "customers"
                and lock["mode"] == "AccessShareLock"
                and lock["granted"]
                for lock in result["locks"]
            )


def test_waiting_only_filter(pool):
    result = monitor_locks(
        pool,
        waiting_only=True,
    )

    assert all(
        not lock["granted"]
        for lock in result["locks"]
    )


def test_waiting_only_summary(pool):
    result = monitor_locks(
        pool,
        waiting_only=True,
    )

    assert result["matched_locks"] == (
        result["summary"]["waiting_locks"]
    )


def test_result_limit(pool):
    result = monitor_locks(pool, limit=1)

    assert result["returned_locks"] <= 1


def test_truncation_consistency(pool):
    result = monitor_locks(pool, limit=1)

    assert result["truncated"] == (
        result["matched_locks"] > 1
    )


@pytest.mark.parametrize("limit", [0, -1, 10001])
def test_invalid_limit(pool, limit):
    with pytest.raises(ValueError):
        monitor_locks(pool, limit=limit)


@pytest.mark.parametrize(
    "threshold",
    [0, -1, 86401],
)
def test_invalid_wait_threshold(pool, threshold):
    with pytest.raises(ValueError):
        monitor_locks(
            pool,
            long_wait_seconds=threshold,
        )


def test_custom_wait_threshold(pool):
    result = monitor_locks(
        pool,
        long_wait_seconds=120,
    )

    assert result["long_wait_seconds"] == 120


def test_wait_duration(pool):
    result = monitor_locks(pool)

    for lock in result["locks"]:
        duration = lock["wait_duration_seconds"]

        assert duration is None or duration >= 0


def test_blocking_summary(pool):
    result = monitor_locks(pool)

    summary = result["blocking_summary"]

    assert summary["blocking_relationships"] >= 0
    assert summary["blocked_sessions"] >= 0
    assert summary["blocking_sessions"] >= 0


def test_blocking_result_limit(pool):
    result = monitor_locks(pool, limit=1)

    assert len(result["blocking_relationships"]) <= 1


def test_findings_consistency(pool):
    result = monitor_locks(pool)

    assert result["finding_count"] >= len(
        result["findings"]
    )


def test_sensitive_details_not_exposed(pool):
    result = monitor_locks(pool)

    for lock in result["locks"]:
        assert "query" not in lock
        assert "client_addr" not in lock
        assert "password" not in lock


def test_connection_recovery(pool):
    with pytest.raises(ValueError):
        monitor_locks(pool, long_wait_seconds=0)

    assert monitor_locks(pool)["database"]