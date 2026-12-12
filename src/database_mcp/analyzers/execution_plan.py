from collections import Counter
from collections.abc import Iterator

from database_mcp.contracts import Row


def walk_plan(plan: dict) -> Iterator[dict]:
    """Traverse all nodes in a PostgreSQL execution plan."""

    yield plan

    for child in plan.get("Plans", []):
        yield from walk_plan(child)


def analyze_execution_plan(plan: dict) -> Row:
    """Analyze estimated PostgreSQL execution plan operations."""

    nodes = list(walk_plan(plan))

    node_counts = Counter(node["Node Type"] for node in nodes)

    sequential_scans = []
    index_scans = []
    findings = []

    for node in nodes:
        node_type = node["Node Type"]

        if node_type == "Seq Scan":
            scan = {
                "table": node.get("Relation Name"),
                "estimated_rows": node.get("Plan Rows", 0),
                "total_cost": node.get("Total Cost", 0),
                "filter": node.get("Filter"),
            }

            sequential_scans.append(scan)

            if scan["filter"]:
                findings.append(
                    {
                        "type": "filtered_sequential_scan",
                        "severity": "info",
                        "table": scan["table"],
                        "message": (
                            "A sequential scan applies a filter. "
                            "Review table size, selectivity and indexes."
                        ),
                    }
                )

        elif node_type in {
            "Index Scan",
            "Index Only Scan",
            "Bitmap Index Scan",
        }:
            index_scans.append(
                {
                    "type": node_type,
                    "table": node.get("Relation Name"),
                    "index": node.get("Index Name"),
                    "condition": node.get("Index Cond"),
                }
            )

        elif node_type == "Nested Loop":
            findings.append(
                {
                    "type": "nested_loop",
                    "severity": "info",
                    "message": ("Review nested loop input sizes and inner relation access paths."),
                }
            )

        elif node_type in {"Sort", "Incremental Sort"}:
            findings.append(
                {
                    "type": "sort_operation",
                    "severity": "info",
                    "sort_keys": node.get("Sort Key", []),
                    "message": (
                        "The query requires sorting. Review ordering and available indexes."
                    ),
                }
            )

    highest_cost_node = max(
        nodes,
        key=lambda node: node.get("Total Cost", 0),
    )

    return {
        "node_count": len(nodes),
        "operation_counts": dict(node_counts),
        "sequential_scans": sequential_scans,
        "index_scans": index_scans,
        "highest_subtree_cost": {
            "node_type": highest_cost_node["Node Type"],
            "table": highest_cost_node.get("Relation Name"),
            "total_cost": highest_cost_node.get("Total Cost", 0),
        },
        "findings": findings,
    }
