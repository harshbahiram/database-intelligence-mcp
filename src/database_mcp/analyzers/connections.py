from collections import Counter
from collections.abc import Iterable
from heapq import nsmallest

from database_mcp.contracts import Row


def summarize_connections(sessions: list[dict]) -> Row:
    """Summarize visible database sessions."""

    states = Counter(session["state"] or "unknown" for session in sessions)

    return connection_summary(states, Counter(row["wait_event_type"] for row in sessions))


def connection_summary(states: Counter, waits: Counter) -> Row:
    return {
        "total_connections": states.total(),
        "active_connections": states["active"],
        "idle_connections": states["idle"],
        "idle_in_transaction": (
            states["idle in transaction"] + states["idle in transaction (aborted)"]
        ),
        "unknown_state_connections": states["unknown"],
        "waiting_connections": states.total() - waits[None],
        "lock_waiting_connections": waits["Lock"],
        "state_distribution": dict(sorted(states.items())),
    }


def analyze_connections(
    sessions: list[dict],
    long_query_seconds: int = 60,
    long_transaction_seconds: int = 300,
    idle_transaction_seconds: int = 60,
) -> list[Row]:
    """Identify potentially problematic database sessions."""

    findings = []

    for session in sessions:
        identity = {
            "pid": session["pid"],
            "username": session["username"],
        }

        state = session["state"]

        query_duration = session["query_duration_seconds"]
        transaction_duration = session["transaction_duration_seconds"]
        state_duration = session["state_duration_seconds"]

        if (
            state == "active"
            and query_duration is not None
            and query_duration >= long_query_seconds
        ):
            findings.append(
                {
                    **identity,
                    "type": "long_running_query",
                    "severity": "warning",
                    "duration_seconds": query_duration,
                    "message": "A query has exceeded the duration threshold.",
                    "recommendation": (
                        "Review the query execution plan and investigate resource contention."
                    ),
                }
            )

        if transaction_duration is not None and transaction_duration >= long_transaction_seconds:
            findings.append(
                {
                    **identity,
                    "type": "long_running_transaction",
                    "severity": "warning",
                    "duration_seconds": transaction_duration,
                    "message": "A transaction has remained open for a long time.",
                    "recommendation": (
                        "Review transaction boundaries and application transaction management."
                    ),
                }
            )

        if (
            state
            in {
                "idle in transaction",
                "idle in transaction (aborted)",
            }
            and state_duration is not None
            and state_duration >= idle_transaction_seconds
        ):
            findings.append(
                {
                    **identity,
                    "type": "idle_transaction",
                    "severity": "warning",
                    "duration_seconds": state_duration,
                    "message": "A session is idle inside an open transaction.",
                    "recommendation": (
                        "Ensure the application commits or rolls back transactions promptly."
                    ),
                }
            )

        if session["wait_event_type"] == "Lock":
            findings.append(
                {
                    **identity,
                    "type": "lock_wait",
                    "severity": "info",
                    "message": "A session is waiting to acquire a lock.",
                    "recommendation": ("Investigate blocking transactions and lock contention."),
                }
            )

    return sorted(findings, key=finding_order)


def finding_order(item: Row):
    return (item["severity"] != "warning", -item.get("duration_seconds", 0), item["pid"])


def connection_page(rows: Iterable[Row], state: str | None, limit: int, thresholds: dict) -> Row:
    states: Counter[str] = Counter()
    waits: Counter[str | None] = Counter()
    connections: list[Row] = []
    matched = finding_count = 0

    def observations():
        nonlocal matched, finding_count
        for row in rows:
            current = row["state"] or "unknown"
            states[current] += 1
            waits[row["wait_event_type"]] += 1
            if state is None or current == state:
                matched += 1
                if len(connections) < limit:
                    connections.append(row)
                findings = analyze_connections([row], **thresholds)
                finding_count += len(findings)
                yield from findings

    findings = nsmallest(limit, observations(), key=finding_order)
    return {
        "summary": connection_summary(states, waits),
        "matched_connections": matched,
        "returned_connections": len(connections),
        "connections": connections,
        "truncated": matched > limit,
        "finding_count": finding_count,
        "findings": findings,
        "findings_truncated": finding_count > limit,
    }
