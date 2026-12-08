import pytest

from database_mcp.analyzers.locks import (
    analyze_lock_contention,
    summarize_blocking,
    summarize_locks,
)


@pytest.fixture
def locks():
    return [
        {
            "pid": 101,
            "lock_type": "relation",
            "mode": "AccessShareLock",
            "granted": True,
            "wait_duration_seconds": None,
        },
        {
            "pid": 102,
            "lock_type": "relation",
            "mode": "AccessExclusiveLock",
            "granted": False,
            "wait_duration_seconds": 60,
        },
    ]


@pytest.fixture
def relationships():
    return [
        {
            "blocked_pid": 102,
            "blocking_pid": 101,
        },
        {
            "blocked_pid": 103,
            "blocking_pid": 101,
        },
    ]


def test_empty_lock_summary():
    result = summarize_locks([])

    assert result["total_locks"] == 0
    assert result["waiting_locks"] == 0


def test_lock_counts(locks):
    result = summarize_locks(locks)

    assert result["total_locks"] == 2
    assert result["granted_locks"] == 1
    assert result["waiting_locks"] == 1


def test_waiting_sessions(locks):
    result = summarize_locks(locks)

    assert result["waiting_sessions"] == 1


def test_unique_waiting_sessions(locks):
    locks.append(dict(locks[1]))

    result = summarize_locks(locks)

    assert result["waiting_locks"] == 2
    assert result["waiting_sessions"] == 1


def test_lock_type_distribution(locks):
    result = summarize_locks(locks)

    assert result["lock_type_distribution"] == {
        "relation": 2,
    }


def test_lock_mode_distribution(locks):
    result = summarize_locks(locks)

    assert result["lock_mode_distribution"] == {
        "AccessExclusiveLock": 1,
        "AccessShareLock": 1,
    }


def test_empty_blocking_summary():
    result = summarize_blocking([])

    assert result["blocked_sessions"] == 0
    assert result["blocking_sessions"] == 0


def test_blocking_summary(relationships):
    result = summarize_blocking(relationships)

    assert result["blocking_relationships"] == 2
    assert result["blocked_sessions"] == 2
    assert result["blocking_sessions"] == 1


def test_multiple_blockers():
    relationships = [
        {"blocked_pid": 103, "blocking_pid": 101},
        {"blocked_pid": 103, "blocking_pid": 102},
    ]

    result = summarize_blocking(relationships)

    assert result["blocked_sessions"] == 1
    assert result["blocking_sessions"] == 2


def test_prepared_transaction_summary():
    result = summarize_blocking([
        {"blocked_pid": 102, "blocking_pid": 0}
    ])

    assert result["prepared_transaction_blockers"]
    assert result["blocking_sessions"] == 0


@pytest.mark.parametrize(
    ("duration", "expected"),
    [
        (29, False),
        (30, True),
        (60, True),
        (None, False),
    ],
)
def test_long_wait_threshold(
    locks,
    duration,
    expected,
):
    locks[1]["wait_duration_seconds"] = duration

    findings = analyze_lock_contention(locks, [])

    detected = any(
        item["type"] == "long_lock_wait"
        for item in findings
    )

    assert detected is expected


def test_granted_lock_not_flagged(locks):
    locks[0]["wait_duration_seconds"] = 100

    findings = analyze_lock_contention(
        [locks[0]],
        [],
    )

    assert findings == []


def test_multiple_blocked_sessions(relationships):
    findings = analyze_lock_contention(
        [],
        relationships,
    )

    finding = next(
        item for item in findings
        if item["type"] == "multiple_blocked_sessions"
    )

    assert finding["blocking_pid"] == 101
    assert finding["blocked_session_count"] == 2


def test_duplicate_relationship_not_double_counted():
    relationships = [
        {"blocked_pid": 102, "blocking_pid": 101},
        {"blocked_pid": 102, "blocking_pid": 101},
    ]

    findings = analyze_lock_contention(
        [],
        relationships,
    )

    assert not any(
        item["type"] == "multiple_blocked_sessions"
        for item in findings
    )


def test_prepared_transaction_finding():
    findings = analyze_lock_contention(
        [],
        [{"blocked_pid": 102, "blocking_pid": 0}],
    )

    assert findings[0]["type"] == (
        "prepared_transaction_blocker"
    )


def test_contention_finding(relationships):
    findings = analyze_lock_contention(
        [],
        relationships,
    )

    assert any(
        item["type"] == "lock_contention_detected"
        for item in findings
    )


def test_custom_wait_threshold(locks):
    findings = analyze_lock_contention(
        locks,
        [],
        long_wait_seconds=120,
    )

    assert findings == []


def test_multiple_findings(locks, relationships):
    findings = analyze_lock_contention(
        locks,
        relationships,
    )

    assert len(findings) == 3


def test_recommendations(locks, relationships):
    findings = analyze_lock_contention(
        locks,
        relationships,
    )

    assert all(
        finding["recommendation"]
        for finding in findings
    )


def test_no_contention():
    assert analyze_lock_contention([], []) == []
