# database-intelligence-mcp

## Query Engine

The query engine enables AI assistants to inspect and query PostgreSQL databases through controlled, read-only MCP tools.

| Tool | Description |
|---|---|
| `preview_table` | Preview authorized table columns with configurable row limits. |
| `validate_query` | Validate SQL against the application security policy without executing it. |
| `execute_query` | Execute validated SQL using read-only transactions and bounded result retrieval. |

## Security Architecture

The server implements multiple layers of database protection:

- Restricted PostgreSQL database role.
- Database-native table and column permissions.
- Explicit read-only transactions.
- SQLGlot-based AST validation.
- Single-statement query enforcement.
- SQL function allowlisting.
- Parameterized SQL values and safe identifier composition.
- Configurable statement timeout.
- Configurable query length and result row limits.
- Restrictions on explicitly qualified system schema access.
- Server-side cursors for bounded result retrieval.

## Query Configuration

| Environment Variable | Default | Description |
|---|---:|---|
| `QUERY_DEFAULT_LIMIT` | 100 | Default number of returned rows. |
| `QUERY_MAX_ROWS` | 1000 | Maximum permitted result rows. |
| `QUERY_MAX_LENGTH` | 10000 | Maximum SQL query length in characters. |
| `DB_STATEMENT_TIMEOUT` | 10000 | Statement timeout in milliseconds. |

## Security Limitations

SQL validation is a defense-in-depth mechanism and does not replace PostgreSQL authorization.

Database administrators must configure appropriate table and column permissions to protect confidential information.

The current implementation is intended for trusted database environments with restricted database roles. Arbitrary untrusted functions, operators, views, extensions and database objects are not fully isolated.

Result row limits do not guarantee a maximum response size in bytes or a maximum amount of database computation.

SQL validation does not guarantee that a query is semantically valid or executable.

Production deployment requires additional security review, resource controls and appropriate access management.

## Testing

The project includes automated tests covering configuration, database connectivity, schema discovery, SQL validation, query execution and database permission enforcement.

Run the test suite:

```bash
python -m pytest -v
```

Run code quality checks:

```bash
ruff check .
ruff format --check .
python -m pip check
```