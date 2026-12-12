import re


def safe_identifier(value: str) -> str:
    """Convert database metadata into a Mermaid-safe identifier."""

    result = re.sub(r"[^a-zA-Z0-9_]", "_", value)

    if not result or result[0].isdigit():
        result = f"_{result}"

    return result


def unique_identifier(
    value: str,
    used: set[str],
) -> str:
    """Generate a unique Mermaid identifier."""

    base = safe_identifier(value)
    identifier = base
    suffix = 2

    while identifier in used:
        identifier = f"{base}_{suffix}"
        suffix += 1

    used.add(identifier)

    return identifier


def infer_cardinality(
    relationship: dict,
    source: dict,
) -> dict:
    """Infer cardinality from nullability and unique keys."""

    foreign_keys = set(relationship["source_columns"])

    columns = {column["column_name"]: column for column in source["columns"]}

    nullable = [columns[name]["is_nullable"] == "YES" for name in foreign_keys]

    if relationship.get("match_type") == "full":
        optional = all(nullable)
    else:
        optional = any(nullable)

    unique_keys = source["unique_keys"]

    unique = any(set(key).issubset(foreign_keys) for key in unique_keys if key)

    return {
        "target_cardinality": ("zero_or_one" if optional else "exactly_one"),
        "source_cardinality": ("zero_or_one" if unique else "zero_or_many"),
        "relationship_type": ("one_to_one" if unique else "one_to_many"),
    }


def generate_mermaid_er(
    entities: list[dict],
    relationships: list[dict],
    include_columns: bool = True,
) -> str:
    """Generate a Mermaid entity relationship diagram."""

    lines = ["erDiagram"]

    used_entities: set[str] = set()
    entity_ids = {}
    entity_map = {}

    for entity in entities:
        key = (
            entity["schema"],
            entity["table"],
        )

        entity_id = unique_identifier(
            f"{entity['schema']}_{entity['table']}",
            used_entities,
        )

        entity_ids[key] = entity_id
        entity_map[key] = entity

        if not include_columns or not entity["columns"]:
            lines.append(f"    {entity_id}")
            continue

        lines.append(f"    {entity_id} {{")

        used_columns: set[str] = set()

        for column in entity["columns"]:
            name = unique_identifier(
                column["column_name"],
                used_columns,
            )

            data_type = safe_identifier(column["data_type"])

            keys = []

            if column["is_primary_key"]:
                keys.append("PK")

            if column["is_foreign_key"]:
                keys.append("FK")

            if column["is_unique_key"]:
                keys.append("UK")

            key_suffix = f" {', '.join(keys)}" if keys else ""

            lines.append(f"        {data_type} {name}{key_suffix}")

        lines.append("    }")

    for relationship in relationships:
        source_key = (
            relationship["source_schema"],
            relationship["source_table"],
        )

        target_key = (
            relationship["target_schema"],
            relationship["target_table"],
        )

        if source_key not in entity_ids or target_key not in entity_ids:
            continue

        cardinality = infer_cardinality(
            relationship,
            entity_map[source_key],
        )

        target_marker = "|o" if cardinality["target_cardinality"] == "zero_or_one" else "||"

        source_marker = "o|" if cardinality["source_cardinality"] == "zero_or_one" else "o{"

        label = safe_identifier(relationship["constraint_name"])

        lines.append(
            f"    {entity_ids[target_key]} "
            f"{target_marker}..{source_marker} "
            f'{entity_ids[source_key]} : "{label}"'
        )

    return "\n".join(lines)
