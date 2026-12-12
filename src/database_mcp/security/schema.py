def validate_schema_name(schema: str) -> None:
    """Reject empty names and PostgreSQL system schemas."""

    if not schema or not schema.strip():
        raise ValueError("Schema name cannot be empty.")

    if schema.lower() == "information_schema" or schema.lower().startswith("pg_"):
        raise ValueError("System schemas are not allowed.")
