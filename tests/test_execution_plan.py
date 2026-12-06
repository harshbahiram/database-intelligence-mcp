from database_mcp.analyzers.execution_plan import (
    analyze_execution_plan,
    walk_plan,
)


def test_walk_single_node() -> None:
    plan = {"Node Type": "Seq Scan"}

    assert list(walk_plan(plan)) == [plan]


def test_walk_nested_nodes() -> None:
    plan = {
        "Node Type": "Sort",
        "Plans": [
            {
                "Node Type": "Hash Join",
                "Plans": [
                    {"Node Type": "Seq Scan"},
                    {"Node Type": "Index Scan"},
                ],
            }
        ],
    }

    nodes = list(walk_plan(plan))

    assert len(nodes) == 4


def test_operation_counts() -> None:
    plan = {
        "Node Type": "Hash Join",
        "Plans": [
            {"Node Type": "Seq Scan"},
            {"Node Type": "Seq Scan"},
        ],
    }

    result = analyze_execution_plan(plan)

    assert result["node_count"] == 3
    assert result["operation_counts"]["Seq Scan"] == 2
    assert result["operation_counts"]["Hash Join"] == 1


def test_sequential_scan() -> None:
    plan = {
        "Node Type": "Seq Scan",
        "Relation Name": "customers",
        "Plan Rows": 100,
        "Total Cost": 20.5,
    }

    result = analyze_execution_plan(plan)

    assert len(result["sequential_scans"]) == 1
    assert result["sequential_scans"][0]["table"] == "customers"
    assert result["findings"] == []


def test_filtered_sequential_scan() -> None:
    plan = {
        "Node Type": "Seq Scan",
        "Relation Name": "customers",
        "Filter": "(city = 'Pune')",
    }

    result = analyze_execution_plan(plan)

    assert len(result["findings"]) == 1
    assert result["findings"][0]["type"] == (
        "filtered_sequential_scan"
    )


def test_index_scan() -> None:
    plan = {
        "Node Type": "Index Scan",
        "Relation Name": "customers",
        "Index Name": "customers_pkey",
        "Index Cond": "(id = 1)",
    }

    result = analyze_execution_plan(plan)

    assert len(result["index_scans"]) == 1
    assert result["index_scans"][0]["index"] == "customers_pkey"
    assert result["sequential_scans"] == []


def test_index_only_scan() -> None:
    plan = {
        "Node Type": "Index Only Scan",
        "Index Name": "customers_pkey",
    }

    result = analyze_execution_plan(plan)

    assert result["index_scans"][0]["type"] == "Index Only Scan"


def test_bitmap_index_scan() -> None:
    plan = {
        "Node Type": "Bitmap Heap Scan",
        "Plans": [
            {
                "Node Type": "Bitmap Index Scan",
                "Index Name": "customers_city_idx",
            }
        ],
    }

    result = analyze_execution_plan(plan)

    assert result["node_count"] == 2
    assert len(result["index_scans"]) == 1


def test_nested_loop_finding() -> None:
    plan = {"Node Type": "Nested Loop"}

    result = analyze_execution_plan(plan)

    assert result["findings"][0]["type"] == "nested_loop"


def test_sort_finding() -> None:
    plan = {
        "Node Type": "Sort",
        "Sort Key": ["name"],
    }

    result = analyze_execution_plan(plan)

    assert result["findings"][0]["type"] == "sort_operation"
    assert result["findings"][0]["sort_keys"] == ["name"]


def test_highest_subtree_cost() -> None:
    plan = {
        "Node Type": "Sort",
        "Total Cost": 50.0,
        "Plans": [
            {
                "Node Type": "Seq Scan",
                "Total Cost": 30.0,
            }
        ],
    }

    result = analyze_execution_plan(plan)

    assert result["highest_subtree_cost"]["node_type"] == "Sort"
    assert result["highest_subtree_cost"]["total_cost"] == 50.0


def test_simple_result_plan() -> None:
    plan = {
        "Node Type": "Result",
        "Total Cost": 0.01,
    }

    result = analyze_execution_plan(plan)

    assert result["node_count"] == 1
    assert result["findings"] == []
    assert result["index_scans"] == []
    assert result["sequential_scans"] == []