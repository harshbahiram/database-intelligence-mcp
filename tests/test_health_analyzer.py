import pytest

from database_mcp.analyzers.health import (
    analyze_database_health,
    calculate_ratio,
)


@pytest.fixture
def metrics():
    return {
        "server_connections": 10,
        "max_connections": 100,
        "blocks_hit": 9900,
        "blocks_read": 100,
        "transactions_committed": 990,
        "transactions_rolled_back": 10,
        "deadlocks": 0,
    }


@pytest.mark.parametrize(
    ("numerator", "denominator", "expected"),
    [
        (50, 100, 50.0),
        (0, 100, 0.0),
        (100, 100, 100.0),
        (1, 3, 33.33),
        (0, 0, None),
    ],
)
def test_calculate_ratio(
    numerator,
    denominator,
    expected,
):
    assert (
        calculate_ratio(
            numerator,
            denominator,
        )
        == expected
    )


def test_healthy_database(metrics):
    result = analyze_database_health(metrics)

    assert result["status"] == "healthy"
    assert result["findings"] == []


def test_connection_usage(metrics):
    result = analyze_database_health(metrics)

    assert result["connection_usage_percentage"] == 10.0


def test_cache_hit_ratio(metrics):
    result = analyze_database_health(metrics)

    assert result["cache_hit_ratio"] == 99.0


def test_rollback_ratio(metrics):
    result = analyze_database_health(metrics)

    assert result["rollback_ratio"] == 1.0


@pytest.mark.parametrize(
    ("connections", "expected"),
    [
        (74, "healthy"),
        (75, "warning"),
        (89, "warning"),
        (90, "critical"),
        (100, "critical"),
    ],
)
def test_connection_thresholds(
    metrics,
    connections,
    expected,
):
    metrics["server_connections"] = connections

    result = analyze_database_health(metrics)

    assert result["status"] == expected


def test_low_cache_hit_ratio(metrics):
    metrics["blocks_hit"] = 800
    metrics["blocks_read"] = 200

    result = analyze_database_health(metrics)

    assert result["status"] == "warning"
    assert result["findings"][0]["type"] == "low_cache_hit_ratio"


def test_small_cache_workload(metrics):
    metrics["blocks_hit"] = 5
    metrics["blocks_read"] = 5

    result = analyze_database_health(metrics)

    assert result["status"] == "healthy"


def test_high_rollback_ratio(metrics):
    metrics["transactions_committed"] = 80
    metrics["transactions_rolled_back"] = 20

    result = analyze_database_health(metrics)

    assert result["status"] == "warning"
    assert result["findings"][0]["type"] == "high_rollback_ratio"


def test_small_transaction_workload(metrics):
    metrics["transactions_committed"] = 1
    metrics["transactions_rolled_back"] = 1

    result = analyze_database_health(metrics)

    assert result["status"] == "healthy"


def test_deadlock_warning(metrics):
    metrics["deadlocks"] = 1

    result = analyze_database_health(metrics)

    assert result["status"] == "warning"
    assert result["findings"][0]["type"] == "deadlocks_detected"


def test_critical_status_priority(metrics):
    metrics["server_connections"] = 95
    metrics["deadlocks"] = 2

    result = analyze_database_health(metrics)

    assert result["status"] == "critical"
    assert result["finding_count"] == 2


def test_no_cache_observations(metrics):
    metrics["blocks_hit"] = 0
    metrics["blocks_read"] = 0

    result = analyze_database_health(metrics)

    assert result["cache_hit_ratio"] is None


def test_no_transactions(metrics):
    metrics["transactions_committed"] = 0
    metrics["transactions_rolled_back"] = 0

    result = analyze_database_health(metrics)

    assert result["rollback_ratio"] is None


def test_findings_consistency(metrics):
    metrics["server_connections"] = 95
    metrics["deadlocks"] = 1

    result = analyze_database_health(metrics)

    assert result["finding_count"] == len(result["findings"])


def test_findings_have_recommendations(metrics):
    metrics["server_connections"] = 95

    result = analyze_database_health(metrics)

    assert all(finding["recommendation"] for finding in result["findings"])
