import pytest

from database_mcp.analyzers.index_usage import (
    classify_index_usage,
    summarize_index_usage,
)


def make_index(**overrides) -> dict:
    return {
        "is_primary": False,
        "is_unique": False,
        "is_valid": True,
        "is_ready": True,
        "supports_constraint": False,
        "index_scans": 0,
        "size_bytes": 16384,
        **overrides,
    }


@pytest.mark.parametrize(
    "overrides",
    [
        {"is_primary": True},
        {"is_unique": True},
        {"supports_constraint": True},
    ],
)
def test_protected_index(overrides: dict) -> None:
    assert classify_index_usage(make_index(**overrides)) == "protected"


@pytest.mark.parametrize(
    "overrides",
    [
        {"is_valid": False},
        {"is_ready": False},
    ],
)
def test_invalid_index(overrides: dict) -> None:
    assert classify_index_usage(make_index(**overrides)) == "invalid"


def test_used_index() -> None:
    index = make_index(index_scans=100)

    assert classify_index_usage(index) == "used"


def test_potentially_unused_index() -> None:
    index = make_index(index_scans=0)

    assert classify_index_usage(index) == ("potentially_unused")


def test_unknown_index_usage() -> None:
    index = make_index(index_scans=None)

    assert classify_index_usage(index) == "unknown"


def test_invalid_index_priority() -> None:
    index = make_index(
        is_primary=True,
        is_valid=False,
    )

    assert classify_index_usage(index) == "invalid"


def test_protected_index_with_scans() -> None:
    index = make_index(
        is_unique=True,
        index_scans=100,
    )

    assert classify_index_usage(index) == "protected"


def test_index_usage_summary() -> None:
    indexes = [
        make_index(index_scans=10),
        make_index(index_scans=0),
        make_index(is_primary=True),
        make_index(is_valid=False),
        make_index(index_scans=None),
    ]

    result = summarize_index_usage(indexes)

    assert result["total_indexes"] == 5
    assert result["used_indexes"] == 1
    assert result["potentially_unused_indexes"] == 1
    assert result["protected_indexes"] == 1
    assert result["invalid_indexes"] == 1
    assert result["unknown_indexes"] == 1
    assert result["total_size_bytes"] == 81920
    assert result["potentially_unused_size_bytes"] == 16384


def test_empty_index_summary() -> None:
    result = summarize_index_usage([])

    assert all(value == 0 for value in result.values())


def test_unused_index_storage() -> None:
    indexes = [
        make_index(size_bytes=1000),
        make_index(size_bytes=2000),
        make_index(
            index_scans=50,
            size_bytes=3000,
        ),
    ]

    result = summarize_index_usage(indexes)

    assert result["total_size_bytes"] == 6000
    assert result["potentially_unused_size_bytes"] == 3000
