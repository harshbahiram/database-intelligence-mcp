import pytest

from database_mcp.analyzers.quality_scoring import (
    calculate_quality_score,
    classify_quality,
    validate_weights,
)


@pytest.mark.parametrize(
    ("score", "grade"),
    [
        (100, "A"),
        (90, "A"),
        (89.99, "B"),
        (80, "B"),
        (79.99, "C"),
        (70, "C"),
        (69.99, "D"),
        (60, "D"),
        (59.99, "F"),
        (0, "F"),
        (None, None),
    ],
)
def test_quality_grades(score, grade):
    assert classify_quality(score)["grade"] == grade


def test_default_weights():
    assert validate_weights() == {
        "completeness": 40.0,
        "uniqueness": 30.0,
        "referential_integrity": 30.0,
    }


def test_weighted_score():
    result = calculate_quality_score(
        {
            "completeness": 90,
            "uniqueness": 80,
            "referential_integrity": 100,
        }
    )

    assert result["overall_score"] == 90.0
    assert result["grade"] == "A"
    assert result["evaluated_dimensions"] == 3


def test_missing_dimension():
    result = calculate_quality_score(
        {
            "completeness": 90,
            "uniqueness": 80,
            "referential_integrity": None,
        }
    )

    assert result["overall_score"] == 85.71
    assert result["evaluated_dimensions"] == 2
    assert result["weight_coverage_percentage"] == 70.0


def test_single_dimension():
    result = calculate_quality_score(
        {
            "completeness": 75,
        }
    )

    assert result["overall_score"] == 75.0
    assert result["grade"] == "C"


def test_no_dimensions():
    result = calculate_quality_score({})

    assert result["overall_score"] is None
    assert result["grade"] is None
    assert result["status"] == "not_evaluated"


def test_zero_score_is_included():
    result = calculate_quality_score(
        {
            "completeness": 0,
        }
    )

    assert result["overall_score"] == 0
    assert result["grade"] == "F"
    assert result["evaluated_dimensions"] == 1


def test_custom_weights():
    result = calculate_quality_score(
        {
            "completeness": 100,
            "uniqueness": 50,
        },
        {
            "completeness": 80,
            "uniqueness": 20,
            "referential_integrity": 0,
        },
    )

    assert result["overall_score"] == 90.0


def test_zero_weight_excluded():
    result = calculate_quality_score(
        {
            "completeness": 100,
            "uniqueness": 0,
        },
        {"uniqueness": 0},
    )

    assert result["overall_score"] == 100.0
    assert result["dimensions"]["uniqueness"]["included"] is False


def test_partial_weight_override():
    result = validate_weights(
        {
            "completeness": 60,
        }
    )

    assert result["completeness"] == 60
    assert result["uniqueness"] == 30


@pytest.mark.parametrize(
    "weights",
    [
        {"unknown": 10},
        {"completeness": -1},
        {"completeness": 101},
        {"completeness": float("nan")},
        {"completeness": float("inf")},
        {
            "completeness": 0,
            "uniqueness": 0,
            "referential_integrity": 0,
        },
    ],
)
def test_invalid_weights(weights):
    with pytest.raises(ValueError):
        validate_weights(weights)


@pytest.mark.parametrize(
    "score",
    [-1, 101, float("nan"), float("inf")],
)
def test_invalid_dimension_score(score):
    with pytest.raises(ValueError):
        calculate_quality_score(
            {
                "completeness": score,
            }
        )


def test_unknown_dimension():
    with pytest.raises(ValueError):
        calculate_quality_score(
            {
                "unknown": 100,
            }
        )


def test_effective_weights():
    result = calculate_quality_score(
        {
            "completeness": 90,
            "uniqueness": 80,
        }
    )

    effective_weights = sum(
        dimension["effective_weight"] for dimension in result["dimensions"].values()
    )

    assert effective_weights == pytest.approx(100, abs=0.02)


def test_contribution_consistency():
    result = calculate_quality_score(
        {
            "completeness": 90,
            "uniqueness": 80,
            "referential_integrity": 100,
        }
    )

    contributions = sum(
        dimension["contribution"]
        for dimension in result["dimensions"].values()
        if dimension["contribution"] is not None
    )

    assert contributions == pytest.approx(
        result["overall_score"],
        abs=0.02,
    )


def test_only_unavailable_weighted_dimension():
    result = calculate_quality_score(
        {"completeness": 100},
        {
            "completeness": 0,
            "uniqueness": 100,
            "referential_integrity": 0,
        },
    )

    assert result["overall_score"] is None
