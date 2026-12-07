from psycopg_pool import ConnectionPool


def list_schemas(pool: ConnectionPool) -> list[dict]:
    query = """
        SELECT schema_name
        FROM information_schema.schemata
        WHERE schema_name NOT IN ('information_schema', 'pg_catalog')
          AND schema_name NOT LIKE 'pg_%'
        ORDER BY schema_name
    """

    with pool.connection() as conn:
        return conn.execute(query).fetchall()


def list_tables(
    pool: ConnectionPool,
    schema: str = "public",
) -> list[dict]:
    query = """
        SELECT table_name, table_type
        FROM information_schema.tables
        WHERE table_schema = %s
        ORDER BY table_name
    """

    with pool.connection() as conn:
        return conn.execute(query, (schema,)).fetchall()


def describe_table(
    pool: ConnectionPool,
    table: str,
    schema: str = "public",
) -> dict:
    columns_query = """
        SELECT
            column_name,
            data_type,
            udt_name,
            is_nullable,
            column_default,
            character_maximum_length,
            numeric_precision,
            numeric_scale,
            is_identity
        FROM information_schema.columns
        WHERE table_schema = %s
          AND table_name = %s
        ORDER BY ordinal_position
    """

    constraints_query = """
        SELECT
            c.conname AS constraint_name,
            CASE c.contype
                WHEN 'p' THEN 'PRIMARY KEY'
                WHEN 'f' THEN 'FOREIGN KEY'
                WHEN 'u' THEN 'UNIQUE'
                WHEN 'c' THEN 'CHECK'
                WHEN 'x' THEN 'EXCLUSION'
            END AS constraint_type,
            pg_get_constraintdef(c.oid) AS definition
        FROM pg_constraint AS c
        JOIN pg_class AS t ON t.oid = c.conrelid
        JOIN pg_namespace AS n ON n.oid = t.relnamespace
        WHERE n.nspname = %s
          AND t.relname = %s
          AND c.contype IN ('p', 'f', 'u', 'c', 'x')
        ORDER BY constraint_type, constraint_name
    """

    with pool.connection() as conn:
        columns = conn.execute(columns_query, (schema, table)).fetchall()

        if not columns:
            raise ValueError(f"Table '{schema}.{table}' not found or inaccessible.")

        constraints = conn.execute(constraints_query, (schema, table)).fetchall()

    return {
        "schema": schema,
        "table": table,
        "columns": columns,
        "constraints": constraints,
    }


def get_relationships(
    pool: ConnectionPool,
    schema: str = "public",
) -> list[dict]:
    query = """
        SELECT
            c.conname AS constraint_name,
            sn.nspname AS source_schema,
            st.relname AS source_table,
            tn.nspname AS target_schema,
            tt.relname AS target_table,
            CASE c.confmatchtype
                WHEN 'f' THEN 'full'
                WHEN 's' THEN 'simple'
                ELSE 'unsupported'
            END AS match_type,
            array_agg(sa.attname ORDER BY k.position) AS source_columns,
            array_agg(ta.attname ORDER BY k.position) AS target_columns
        FROM pg_constraint AS c
        JOIN pg_class AS st ON st.oid = c.conrelid
        JOIN pg_class AS tt ON tt.oid = c.confrelid
        JOIN pg_namespace AS sn ON sn.oid = st.relnamespace
        JOIN pg_namespace AS tn ON tn.oid = tt.relnamespace
        CROSS JOIN LATERAL
            unnest(c.conkey, c.confkey)
            WITH ORDINALITY AS k(source_key, target_key, position)
        JOIN pg_attribute AS sa
            ON sa.attrelid = st.oid AND sa.attnum = k.source_key
        JOIN pg_attribute AS ta
            ON ta.attrelid = tt.oid AND ta.attnum = k.target_key
        WHERE c.contype = 'f'
          AND sn.nspname = %s
          AND has_schema_privilege(sn.oid, 'USAGE')
          AND has_schema_privilege(tn.oid, 'USAGE')
          AND has_table_privilege(st.oid, 'SELECT')
          AND has_table_privilege(tt.oid, 'SELECT')
        GROUP BY
            c.oid, c.conname, sn.nspname,
            st.relname, tn.nspname, tt.relname
        ORDER BY source_table, constraint_name
    """

    with pool.connection() as conn:
        return conn.execute(query, (schema,)).fetchall()


def get_table_statistics(
    pool: ConnectionPool,
    table: str,
    schema: str = "public",
) -> dict:
    query = """
        SELECT
            n.nspname AS schema,
            c.relname AS table,
            s.n_live_tup AS estimated_rows,
            s.n_dead_tup AS estimated_dead_rows,
            pg_table_size(c.oid) AS table_size_bytes,
            pg_indexes_size(c.oid) AS index_size_bytes,
            pg_total_relation_size(c.oid) AS total_size_bytes,
            s.seq_scan AS sequential_scans,
            s.idx_scan AS index_scans,
            s.last_analyze::text AS last_analyze,
            s.last_autoanalyze::text AS last_autoanalyze,
            (
                SELECT COUNT(*)
                FROM pg_index AS i
                WHERE i.indrelid = c.oid
            ) AS index_count
        FROM pg_class AS c
        JOIN pg_namespace AS n ON n.oid = c.relnamespace
        LEFT JOIN pg_stat_user_tables AS s ON s.relid = c.oid
        WHERE n.nspname = %s
          AND c.relname = %s
          AND c.relkind = 'r'
          AND has_schema_privilege(n.oid, 'USAGE')
          AND has_table_privilege(c.oid, 'SELECT')
    """

    with pool.connection() as conn:
        result = conn.execute(query, (schema, table)).fetchone()

    if result is None:
        raise ValueError(f"Table '{schema}.{table}' not found or inaccessible.")

    return result
