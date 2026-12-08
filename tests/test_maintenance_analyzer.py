import pytest

from database_mcp.analyzers.maintenance import (
    analyze_table_maintenance,
    summarize_maintenance,
)


@pytest.fixture
def table():
    return {
        "live_tuples": 10000,
        "dead_tuples": 100,
        "modified_since_analyze": 100,
        "last_vacuum": None,
        "last_autovacuum": "2026-12-01",
        "last_analyze": None,
        "last_autoanalyze": "2026-12-01",
    }


def test_healthy_table(table):
    result = analyze_table_maintenance(table)

    assert result["status"] == "healthy"
    assert result["findings"] == []


def test_dead_tuple_percentage(table):
    table["live_tuples"] = 8000
    table["dead_tuples"] = 2000

    result = analyze_table_maintenance(table)

    assert result["dead_tuple_percentage"] == 20.0


def test_high_dead_tuple_ratio(table):
    table["dead_tuples"] = 5000

    result = analyze_table_maintenance(table)

    assert result["status"] == "warning"
    assert result["findings"][0]["type"] == (
        "high_dead_tuple_ratio"
    )


@pytest.mark.parametrize(
    ("live", "dead", "expected"),
    [
        (4000, 999, False),
        (4000, 1000, True),
        (9000, 1000, False),
        (3000, 1000, True),
    ],
)
def test_dead_tuple_thresholds(
    table,
    live,
    dead,
    expected,
):
    table["live_tuples"] = live
    table["dead_tuples"] = dead

    result = analyze_table_maintenance(table)

    detected = any(
        item["type"] == "high_dead_tuple_ratio"
        for item in result["findings"]
    )

    assert detected is expected


def test_small_table_no_warning(table):
    table["live_tuples"] = 10
    table["dead_tuples"] = 10

    result = analyze_table_maintenance(table)

    assert result["status"] == "healthy"


def test_modification_percentage(table):
    table["modified_since_analyze"] = 2000

    result = analyze_table_maintenance(table)

    assert result["modification_percentage"] == 20.0


def test_stale_statistics(table):
    table["modified_since_analyze"] = 5000

    result = analyze_table_maintenance(table)

    assert result["findings"][0]["type"] == (
        "potentially_stale_statistics"
    )


def test_modifications_with_zero_live_rows(table):
    table["live_tuples"] = 0
    table["modified_since_analyze"] = 1000

    result = analyze_table_maintenance(table)

    assert result["modification_percentage"] is None

    assert any(
        item["type"] == "potentially_stale_statistics"
        for item in result["findings"]
    )


def test_no_recorded_vacuum(table):
    table["last_autovacuum"] = None

    result = analyze_table_maintenance(table)

    assert result["status"] == "review"
    assert result["findings"][0]["type"] == (
        "no_recorded_vacuum"
    )


def test_no_recorded_analyze(table):
    table["last_autoanalyze"] = None

    result = analyze_table_maintenance(table)

    assert result["status"] == "review"
    assert result["findings"][0]["type"] == (
        "no_recorded_analyze"
    )


def test_manual_maintenance_history(table):
    table["last_autovacuum"] = None
    table["last_autoanalyze"] = None
    table["last_vacuum"] = "2026-12-01"
    table["last_analyze"] = "2026-12-01"

    result = analyze_table_maintenance(table)

    assert result["status"] == "healthy"


def test_warning_priority(table):
    table["dead_tuples"] = 5000
    table["last_autoanalyze"] = None

    result = analyze_table_maintenance(table)

    assert result["status"] == "warning"
    assert result["finding_count"] == 2


def test_empty_table(table):
    table["live_tuples"] = 0
    table["dead_tuples"] = 0
    table["modified_since_analyze"] = 0

    result = analyze_table_maintenance(table)

    assert result["dead_tuple_percentage"] is None
    assert result["modification_percentage"] is None


def test_findings_have_recommendations(table):
    table["dead_tuples"] = 5000

    result = analyze_table_maintenance(table)

    assert all(
        finding["recommendation"]
        for finding in result["findings"]
    )


def test_maintenance_summary(table):
    healthy = {
        **table,
        "maintenance": analyze_table_maintenance(table),
    }

    warning_table = {
        **table,
        "dead_tuples": 5000,
    }

    warning = {
        **warning_table,
        "maintenance": analyze_table_maintenance(
            warning_table
        ),
    }

    result = summarize_maintenance(
        [healthy, warning]
    )

    assert result["total_tables"] == 2
    assert result["healthy_tables"] == 1
    assert result["warning_tables"] == 1
    assert result["total_live_tuples"] == 20000
    assert result["total_dead_tuples"] == 5100


def test_empty_summary():
    result = summarize_maintenance([])

    assert result["total_tables"] == 0
    assert result["total_findings"] == 0
    assert result["overall_dead_tuple_percentage"] is None


def test_review_table_summary(table):
    table["last_autoanalyze"] = None

    result = summarize_maintenance([
        {
            **table,
            "maintenance": analyze_table_maintenance(table),
        }
    ])

    assert result["review_tables"] == 1