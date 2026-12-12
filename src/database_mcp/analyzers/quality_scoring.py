import math

from database_mcp.contracts import Row

DEFAULT_WEIGHTS = {
    "completeness": 40.0,
    "uniqueness": 30.0,
    "referential_integrity": 30.0,
}


def validate_weights(
    weights: dict[str, float] | None = None,
) -> dict[str, float]:
    """Validate and merge quality dimension weights."""

    resolved = DEFAULT_WEIGHTS.copy()

    if weights is not None:
        unknown = weights.keys() - DEFAULT_WEIGHTS.keys()

        if unknown:
            raise ValueError(f"Unknown quality dimensions: {sorted(unknown)}")

        resolved.update(weights)

    for name, weight in resolved.items():
        if not math.isfinite(weight) or not 0 <= weight <= 100:
            raise ValueError(f"Weight for '{name}' must be between 0 and 100.")

    if sum(resolved.values()) == 0:
        raise ValueError("At least one weight must be positive.")

    return resolved


def classify_quality(score: float | None) -> Row:
    """Classify an overall quality score."""

    if score is None:
        return {
            "grade": None,
            "status": "not_evaluated",
        }

    if not math.isfinite(score) or not 0 <= score <= 100:
        raise ValueError("Score must be between 0 and 100.")

    if score >= 90:
        grade, status = "A", "excellent"
    elif score >= 80:
        grade, status = "B", "good"
    elif score >= 70:
        grade, status = "C", "fair"
    elif score >= 60:
        grade, status = "D", "poor"
    else:
        grade, status = "F", "critical"

    return {
        "grade": grade,
        "status": status,
    }


def calculate_quality_score(
    dimensions: dict[str, float | None],
    weights: dict[str, float] | None = None,
) -> Row:
    """Calculate a weighted score using available dimensions."""

    resolved_weights = validate_weights(weights)

    unknown = dimensions.keys() - resolved_weights.keys()

    if unknown:
        raise ValueError(f"Unknown quality dimensions: {sorted(unknown)}")

    for name, value in dimensions.items():
        if value is not None:
            if not math.isfinite(value) or not 0 <= value <= 100:
                raise ValueError(f"Score for '{name}' must be between 0 and 100.")

    active = {
        name: value
        for name, value in dimensions.items()
        if value is not None and resolved_weights[name] > 0
    }

    total_weight = sum(resolved_weights[name] for name in active)

    score = None

    if total_weight > 0:
        score = round(
            sum(value * resolved_weights[name] for name, value in active.items()) / total_weight,
            2,
        )

    breakdown = {}

    for name, weight in resolved_weights.items():
        value = dimensions.get(name)
        included = name in active

        effective_weight = weight / total_weight * 100 if included else 0.0

        breakdown[name] = {
            "score": value,
            "configured_weight": weight,
            "effective_weight": round(effective_weight, 2),
            "included": included,
            "contribution": (round(active[name] * weight / total_weight, 2) if included else None),
        }

    return {
        "overall_score": score,
        **classify_quality(score),
        "dimensions": breakdown,
        "evaluated_dimensions": len(active),
        "total_dimensions": len(resolved_weights),
        "weight_coverage_percentage": round(
            total_weight / sum(resolved_weights.values()) * 100,
            2,
        ),
    }
