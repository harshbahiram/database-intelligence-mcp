from collections import Counter
from collections.abc import Iterable

from database_mcp.contracts import Row


def summarize_locks(locks: list[dict]) -> Row:
    """Summarize granted and waiting locks."""

    lock_types = Counter(lock["lock_type"] for lock in locks)

    lock_modes = Counter(lock["mode"] for lock in locks)

    waiting = [lock for lock in locks if not lock["granted"]]

    return {
        "total_locks": len(locks),
        "granted_locks": len(locks) - len(waiting),
        "waiting_locks": len(waiting),
        "waiting_sessions": len({lock["pid"] for lock in waiting if lock["pid"] is not None}),
        "lock_type_distribution": dict(sorted(lock_types.items())),
        "lock_mode_distribution": dict(sorted(lock_modes.items())),
    }


def summarize_blocking(
    relationships: list[dict],
) -> Row:
    """Summarize blocking relationships."""

    blocked = {item["blocked_pid"] for item in relationships}

    blockers = {item["blocking_pid"] for item in relationships}

    return {
        "blocking_relationships": len(relationships),
        "blocked_sessions": len(blocked),
        "blocking_sessions": len(blockers - {0}),
        "prepared_transaction_blockers": 0 in blockers,
    }


def analyze_lock_contention(
    locks: list[dict],
    relationships: list[dict],
    long_wait_seconds: int = 30,
) -> list[Row]:
    """Identify lock contention requiring investigation."""

    findings: list[Row] = []

    for lock in locks:
        duration = lock["wait_duration_seconds"]

        if not lock["granted"] and duration is not None and duration >= long_wait_seconds:
            findings.append(
                {
                    "type": "long_lock_wait",
                    "severity": "warning",
                    "pid": lock["pid"],
                    "lock_type": lock["lock_type"],
                    "mode": lock["mode"],
                    "duration_seconds": duration,
                    "message": ("A lock request has exceeded the configured wait threshold."),
                    "recommendation": (
                        "Investigate the blocking transaction and review transaction duration."
                    ),
                }
            )

    blocked_by: dict[int, set[int]] = {}

    for relationship in relationships:
        blocker = relationship["blocking_pid"]
        blocked = relationship["blocked_pid"]

        blocked_by.setdefault(
            blocker,
            set(),
        ).add(blocked)

    for blocker, blocked_sessions in blocked_by.items():
        if blocker == 0 or len(blocked_sessions) >= 2:
            findings.append(blocking_finding(blocker, sorted(blocked_sessions)))

    if relationships:
        findings.append(contention_notice())
    return findings


def blocking_finding(blocker: int, blocked_sessions: list[int]) -> Row:
    if blocker == 0:
        return {
            "type": "prepared_transaction_blocker",
            "severity": "warning",
            "blocked_sessions": sorted(blocked_sessions),
            "message": ("A prepared transaction is blocking sessions."),
            "recommendation": (
                "Ask a database administrator to investigate unresolved prepared transactions."
            ),
        }
    return {
        "type": "multiple_blocked_sessions",
        "severity": "warning",
        "blocking_pid": blocker,
        "blocked_sessions": sorted(blocked_sessions),
        "blocked_session_count": len(blocked_sessions),
        "message": ("One session is blocking multiple sessions."),
        "recommendation": ("Review the blocking transaction and application concurrency patterns."),
    }


def contention_notice() -> Row:
    return {
        "type": "lock_contention_detected",
        "severity": "info",
        "message": "Blocking relationships were detected.",
        "recommendation": (
            "Review blocking sessions and conflicting lock requests before taking action."
        ),
    }


def lock_page(rows: Iterable[Row], waiting_only: bool, seconds: int, limit: int) -> Row:
    types: Counter[str] = Counter()
    modes: Counter[str] = Counter()
    waiting_pids = set()
    waiting = matched = finding_count = 0
    details: list[Row] = []
    findings: list[Row] = []
    for row in rows:
        types[row["lock_type"]] += 1
        modes[row["mode"]] += 1
        if not row["granted"]:
            waiting += 1
            if row["pid"] is not None:
                waiting_pids.add(row["pid"])
            entries = analyze_lock_contention([row], [], seconds)
            finding_count += len(entries)
            findings.extend(entries[: limit - len(findings)])
        if not waiting_only or not row["granted"]:
            matched += 1
            if len(details) < limit:
                details.append(row)
    return {
        "summary": {
            "total_locks": types.total(),
            "waiting_locks": waiting,
            "granted_locks": types.total() - waiting,
            "waiting_sessions": len(waiting_pids),
            "lock_type_distribution": dict(sorted(types.items())),
            "lock_mode_distribution": dict(sorted(modes.items())),
        },
        "matched_locks": matched,
        "returned_locks": len(details),
        "locks": details,
        "truncated": matched > limit,
        "findings": findings,
        "finding_count": finding_count,
    }
