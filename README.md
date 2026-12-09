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

## Performance Intelligence

The server provides PostgreSQL performance auditing through
deterministic analysis and read-only database inspection.

### Features

- Estimated query execution plan analysis
- Recursive execution plan interpretation
- Index metadata discovery
- Index storage and usage analysis
- Potentially unused index detection
- Missing foreign key index detection
- Composite foreign key coverage analysis
- Potentially redundant index detection
- Safe index creation SQL recommendations

### Performance Tools

| MCP Tool | Description |
|---|---|
| `explain_query` | Analyze estimated query execution plans |
| `analyze_indexes` | Inspect database indexes |
| `get_index_usage_summary` | Summarize index usage and storage |
| `detect_missing_foreign_key_indexes` | Identify missing index coverage |
| `recommend_indexes` | Generate optimization recommendations |

All performance recommendations are advisory.
The server does not automatically modify database indexes.

For architecture, examples, security and limitations, see
[Performance Intelligence Documentation](docs/performance-intelligence.md).

## Data Quality Intelligence

The server provides automated data quality analysis
through six dedicated MCP tools.

| Tool | Capability |
|---|---|
| `detect_duplicates` | Identify duplicate business records |
| `detect_null_values` | Analyze missing values and completeness |
| `detect_orphan_records` | Detect invalid database references |
| `profile_column` | Generate statistical column profiles |
| `score_table_quality` | Calculate configurable quality scores |
| `generate_data_quality_report` | Generate comprehensive quality audits |

### Quality Assessment Dimensions

- Completeness
- Uniqueness
- Referential integrity

The scoring engine supports configurable weights,
quality grades and assessment coverage.

### Example AI Assistant Requests

- Find duplicate customer email addresses.
- Identify columns containing missing values.
- Check whether orders reference valid customers.
- Analyze the statistical distribution of product prices.
- Calculate the data quality score of the customers table.
- Audit the public schema and recommend improvements.

### Security

Data quality operations use read-only database access,
safe SQL construction and permission validation.

The server generates recommendations without
automatically modifying database records.

### Documentation

See [Data Quality Intelligence](docs/data-quality-intelligence.md)
for architecture, tool parameters, scoring formulas,
security controls, testing and known limitations.

## Operational Intelligence

Database Intelligence MCP provides read-only operational
monitoring and database visualization capabilities.

| Tool | Capability |
|---|---|
| `get_database_health` | Database health monitoring |
| `get_database_size` | Storage utilization analysis |
| `get_active_connections` | Session and connection monitoring |
| `analyze_table_maintenance` | VACUUM and ANALYZE recommendations |
| `get_database_locks` | Lock contention analysis |
| `generate_er_diagram` | Automatic Mermaid ER diagrams |
| `generate_audit_report` | Comprehensive database auditing |

### Example AI Assistant Requests

- Analyze the current database health.
- Identify tables consuming the most storage.
- Find long-running transactions.
- Identify tables requiring maintenance.
- Investigate blocking database sessions.
- Generate an ER diagram of the public schema.
- Perform a comprehensive database audit.

### Comprehensive Audit

```json
{
    "schema": "public",
    "sections": [
        "schema",
        "performance",
        "health",
        "storage",
        "connections",
        "maintenance",
        "locks",
        "diagram",
        "data_quality"
    ],
    "max_tables": 10,
    "limit": 20
}
```

All operational recommendations are advisory. The server
does not automatically modify database records, execute
maintenance commands or terminate database sessions.

For detailed architecture, examples and limitations, see
[Operational Intelligence Documentation](docs/operational-intelligence.md).

## MCP Resources and Prompts

Database Intelligence MCP supports tools, resources,
resource templates, and reusable analysis prompts.

### MCP Capabilities

| Capability | Count |
|---|---:|
| Database intelligence tools | 28 |
| Fixed-URI resources | 5 |
| Dynamic resource templates | 2 |
| Analysis prompts | 10 |

### Resource Examples

- `database://server/info`
- `database://server/capabilities`
- `database://server/security`
- `database://overview`
- `database://schemas`
- `database://schemas/public`
- `database://schemas/public/tables/customers`

### Available Prompts

| Prompt | Purpose |
|---|---|
| explore_database | Database exploration |
| analyze_table | Detailed table analysis |
| audit_database | Comprehensive database audit |
| optimize_query | SQL query optimization |
| review_indexes | Index optimization |
| analyze_execution_plan | Execution plan interpretation |
| audit_data_quality | Data quality assessment |
| diagnose_database_health | Operational health diagnosis |
| diagnose_lock_contention | Lock contention investigation |
| review_database_maintenance | Maintenance assessment |

Prompts provide structured instructions to connected
AI assistants. They do not automatically execute
database operations or apply recommendations.

### Documentation

See [MCP Resources and Prompts](docs/mcp-resources-and-prompts.md)
for architecture, resource templates, prompt arguments,
security considerations, and usage examples.

[![Continuous Integration](https://github.com/harshbahiram/database-intelligence-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/harshbahiram/database-intelligence-mcp/actions/workflows/ci.yml)
## Continuous Integration

The project uses GitHub Actions to automatically verify
code quality, security, compatibility, and reliability.

The CI pipeline performs:

- Python 3.12 and 3.13 compatibility testing.
- Dependency installation and validation.
- Ruff linting and formatting checks.
- PostgreSQL initialization using Docker Compose.
- Unit and database integration testing.
- SQL security regression testing.
- MCP protocol integration testing.
- Statement and branch coverage measurement.
- Automated test report generation.

The minimum required test coverage is 98%.

Test reports and HTML coverage reports are retained
as GitHub Actions artifacts for 14 days.

## Security and Testing

Database Intelligence MCP implements layered security
controls and automated regression testing.

### Security Features

- Read-only PostgreSQL access.
- SQL validation and restricted function execution.
- Least-privilege database permissions.
- Sensitive column access restrictions.
- Connection and execution timeouts.
- Sanitized tool error responses.

### Testing

The project includes unit tests, database integration
tests, security regression tests, connection resilience
tests, and MCP protocol integration tests.

GitHub Actions verifies Python 3.12 and Python 3.13
compatibility and enforces a minimum coverage of 98%.

### Documentation

- [Security Policy](SECURITY.md)
- [Testing and Security Architecture](docs/testing-and-security.md)

Review the documented security limitations before
deploying the server in production.

