import pytest

from database_mcp.analyzers.connections import (
    analyze_connections,
    summarize_connections,
)


@pytest.fixture
def session():
    return {
        "pid": 100,
        "username": "mcp_reader",
        "state": "active",
        "wait_event_type": None,
        "query_duration_seconds": 10,
        "transaction_duration_seconds": 10,
        "state_duration_seconds": 10,
    }


def test_empty_summary():
    result = summarize_connections([])

    assert result["total_connections"] == 0
    assert result["state_distribution"] == {}


def test_active_connection(session):
    result = summarize_connections([session])

    assert result["total_connections"] == 1
    assert result["active_connections"] == 1


def test_idle_connection(session):
    session["state"] = "idle"

    result = summarize_connections([session])

    assert result["idle_connections"] == 1


@pytest.mark.parametrize(
    "state",
    [
        "idle in transaction",
        "idle in transaction (aborted)",
    ],
)
def test_idle_transaction_summary(session, state):
    session["state"] = state

    result = summarize_connections([session])

    assert result["idle_in_transaction"] == 1


def test_unknown_connection_state(session):
    session["state"] = None

    result = summarize_connections([session])

    assert result["unknown_state_connections"] == 1


def test_waiting_connection(session):
    session["wait_event_type"] = "IO"

    result = summarize_connections([session])

    assert result["waiting_connections"] == 1
    assert result["lock_waiting_connections"] == 0


def test_lock_waiting_connection(session):
    session["wait_event_type"] = "Lock"

    result = summarize_connections([session])

    assert result["lock_waiting_connections"] == 1


def test_healthy_session(session):
    assert analyze_connections([session]) == []


@pytest.mark.parametrize(
    ("duration", "expected"),
    [
        (59, False),
        (60, True),
        (120, True),
    ],
)
def test_long_query_threshold(session, duration, expected):
    session["query_duration_seconds"] = duration

    findings = analyze_connections([session])

    detected = any(
        item["type"] == "long_running_query"
        for item in findings
    )

    assert detected is expected


def test_long_transaction(session):
    session["transaction_duration_seconds"] = 300

    findings = analyze_connections([session])

    assert any(
        item["type"] == "long_running_transaction"
        for item in findings
    )


def test_short_transaction(session):
    session["transaction_duration_seconds"] = 299

    assert analyze_connections([session]) == []


def test_idle_transaction_finding(session):
    session["state"] = "idle in transaction"
    session["state_duration_seconds"] = 60

    findings = analyze_connections([session])

    assert findings[0]["type"] == "idle_transaction"


def test_aborted_transaction_finding(session):
    session["state"] = "idle in transaction (aborted)"
    session["state_duration_seconds"] = 120

    findings = analyze_connections([session])

    assert findings[0]["type"] == "idle_transaction"


def test_normal_idle_session(session):
    session["state"] = "idle"
    session["state_duration_seconds"] = 3600
    session["query_duration_seconds"] = None
    session["transaction_duration_seconds"] = None

    assert analyze_connections([session]) == []


def test_lock_wait_finding(session):
    session["wait_event_type"] = "Lock"

    findings = analyze_connections([session])

    assert findings[0]["type"] == "lock_wait"


def test_io_wait_not_flagged(session):
    session["wait_event_type"] = "IO"

    assert analyze_connections([session]) == []


def test_unavailable_session_details(session):
    session["state"] = None
    session["query_duration_seconds"] = None
    session["transaction_duration_seconds"] = None
    session["state_duration_seconds"] = None

    assert analyze_connections([session]) == []


def test_custom_query_threshold(session):
    session["query_duration_seconds"] = 15

    findings = analyze_connections(
        [session],
        long_query_seconds=10,
    )

    assert findings[0]["type"] == "long_running_query"


def test_multiple_findings(session):
    session["query_duration_seconds"] = 120
    session["transaction_duration_seconds"] = 600
    session["wait_event_type"] = "Lock"

    findings = analyze_connections([session])

    assert len(findings) == 3


def test_warning_priority(session):
    session["query_duration_seconds"] = 120
    session["wait_event_type"] = "Lock"

    findings = analyze_connections([session])

    assert findings[0]["severity"] == "warning"
    assert findings[-1]["severity"] == "info"


def test_recommendations_present(session):
    session["query_duration_seconds"] = 120

    findings = analyze_connections([session])

    assert all(
        finding["recommendation"]
        for finding in findings
    )


def test_empty_findings():
    assert analyze_connections([]) == []
