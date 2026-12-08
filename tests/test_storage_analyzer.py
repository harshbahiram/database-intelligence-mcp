import pytest

from database_mcp.analyzers.storage import (
    analyze_storage,
    format_bytes,
    storage_percentage,
    summarize_schema_storage,
    summarize_storage,
)


@pytest.fixture
def tables():
    return [
        {
            "schema": "public",
            "table": "customers",
            "table_size_bytes": 8192,
            "index_size_bytes": 8192,
            "toast_size_bytes": 0,
            "total_size_bytes": 16384,
        },
        {
            "schema": "public",
            "table": "orders",
            "table_size_bytes": 16384,
            "index_size_bytes": 8192,
            "toast_size_bytes": 4096,
            "total_size_bytes": 24576,
        },
        {
            "schema": "analytics",
            "table": "events",
            "table_size_bytes": 32768,
            "index_size_bytes": 8192,
            "toast_size_bytes": 8192,
            "total_size_bytes": 40960,
        },
    ]


@pytest.mark.parametrize(
    ("size", "expected"),
    [
        (0, "0.00 B"),
        (512, "512.00 B"),
        (1024, "1.00 KiB"),
        (1536, "1.50 KiB"),
        (1024**2, "1.00 MiB"),
        (1024**3, "1.00 GiB"),
        (1024**4, "1.00 TiB"),
        (1024**5, "1.00 PiB"),
    ],
)
def test_format_bytes(size, expected):
    assert format_bytes(size) == expected


def test_negative_storage():
    with pytest.raises(ValueError):
        format_bytes(-1)


@pytest.mark.parametrize(
    ("size", "total", "expected"),
    [
        (50, 100, 50.0),
        (0, 100, 0.0),
        (100, 100, 100.0),
        (1, 3, 33.33),
        (0, 0, None),
    ],
)
def test_storage_percentage(size, total, expected):
    assert storage_percentage(size, total) == expected


def test_storage_summary(tables):
    result = summarize_storage(tables)

    assert result["table_count"] == 3
    assert result["table_size_bytes"] == 57344
    assert result["index_size_bytes"] == 24576
    assert result["total_size_bytes"] == 81920


def test_toast_not_double_counted(tables):
    result = summarize_storage(tables)

    assert result["toast_size_bytes"] == 12288

    assert result["total_size_bytes"] == (result["table_size_bytes"] + result["index_size_bytes"])


def test_index_percentage(tables):
    result = summarize_storage(tables)

    assert result["index_percentage"] == 30.0


def test_empty_storage_summary():
    result = summarize_storage([])

    assert result["table_count"] == 0
    assert result["total_size_bytes"] == 0
    assert result["index_percentage"] is None


def test_schema_grouping(tables):
    result = summarize_schema_storage(tables)

    assert len(result) == 2

    schemas = {item["schema"]: item for item in result}

    assert schemas["public"]["table_count"] == 2
    assert schemas["analytics"]["table_count"] == 1


def test_schema_storage_consistency(tables):
    result = summarize_schema_storage(tables)

    assert sum(item["total_size_bytes"] for item in result) == 81920


def test_schema_ordering(tables):
    result = summarize_schema_storage(tables)

    assert result[0]["schema"] == "analytics"


def test_empty_schema_summary():
    assert summarize_schema_storage([]) == []


def test_small_tables_no_findings(tables):
    assert analyze_storage(tables) == []


def test_high_index_storage():
    tables = [
        {
            "schema": "public",
            "table": "events",
            "table_size_bytes": 1024**2,
            "index_size_bytes": 2 * 1024**2,
            "toast_size_bytes": 0,
            "total_size_bytes": 3 * 1024**2,
        }
    ]

    findings = analyze_storage(tables)

    assert any(item["type"] == "high_index_storage" for item in findings)


def test_storage_concentration():
    tables = [
        {
            "schema": "public",
            "table": "events",
            "table_size_bytes": 10 * 1024**2,
            "index_size_bytes": 0,
            "toast_size_bytes": 0,
            "total_size_bytes": 10 * 1024**2,
        }
    ]

    findings = analyze_storage(tables)

    finding = next(item for item in findings if item["type"] == "storage_concentration")

    assert finding["percentage"] == 100.0


def test_high_toast_storage():
    tables = [
        {
            "schema": "public",
            "table": "documents",
            "table_size_bytes": 10 * 1024**2,
            "index_size_bytes": 0,
            "toast_size_bytes": 8 * 1024**2,
            "total_size_bytes": 10 * 1024**2,
        }
    ]

    findings = analyze_storage(tables)

    assert any(item["type"] == "high_toast_storage" for item in findings)


def test_empty_storage_findings():
    assert analyze_storage([]) == []


def test_findings_have_recommendations():
    tables = [
        {
            "schema": "public",
            "table": "events",
            "table_size_bytes": 1024**2,
            "index_size_bytes": 2 * 1024**2,
            "toast_size_bytes": 0,
            "total_size_bytes": 3 * 1024**2,
        }
    ]

    findings = analyze_storage(tables)

    assert all(finding["recommendation"] for finding in findings)
