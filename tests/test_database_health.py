from database_mcp.config import Settings
from database_mcp.database.health import get_database_health


def test_database_information(pool):
    result = get_database_health(pool)

    assert result["database"] == Settings().db_name
    assert result["username"] == Settings().db_user
    assert result["version"]


def test_read_only_status(pool):
    result = get_database_health(pool)

    assert result["read_only"] == "on"


def test_server_uptime(pool):
    result = get_database_health(pool)

    assert result["uptime_seconds"] >= 0
    assert result["server_started_at"]


def test_connection_metrics(pool):
    connections = get_database_health(pool)["connections"]

    assert connections["server_connections"] >= 1
    assert connections["database_connections"] >= 1
    assert connections["max_connections"] > 0


def test_transaction_metrics(pool):
    transactions = get_database_health(pool)["transactions"]

    assert transactions["committed"] >= 0
    assert transactions["rolled_back"] >= 0


def test_cache_metrics(pool):
    cache = get_database_health(pool)["cache"]

    assert cache["blocks_hit"] >= 0
    assert cache["blocks_read"] >= 0


def test_activity_metrics(pool):
    activity = get_database_health(pool)["activity"]

    assert all(
        value >= 0
        for value in activity.values()
    )


def test_temporary_storage(pool):
    storage = get_database_health(pool)["temporary_storage"]

    assert storage["files"] >= 0
    assert storage["bytes"] >= 0


def test_deadlock_metrics(pool):
    reliability = get_database_health(pool)["reliability"]

    assert reliability["deadlocks"] >= 0


def test_health_status(pool):
    health = get_database_health(pool)["health"]

    assert health["status"] in {
        "healthy",
        "warning",
        "critical",
    }


def test_cache_ratio_range(pool):
    ratio = get_database_health(pool)["health"]["cache_hit_ratio"]

    assert ratio is None or 0 <= ratio <= 100


def test_rollback_ratio_range(pool):
    ratio = get_database_health(pool)["health"]["rollback_ratio"]

    assert ratio is None or 0 <= ratio <= 100


def test_findings_count(pool):
    health = get_database_health(pool)["health"]

    assert health["finding_count"] == len(health["findings"])


def test_statistics_reset_field(pool):
    result = get_database_health(pool)

    assert "statistics_reset_at" in result


def test_no_credentials_exposed(pool):
    result = get_database_health(pool)

    assert "password" not in result
    assert "connection_string" not in result


def test_connection_recovery(pool):
    get_database_health(pool)

    with pool.connection() as conn:
        result = conn.execute("SELECT 1 AS value").fetchone()

    assert result["value"] == 1