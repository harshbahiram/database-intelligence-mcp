# Database Intelligence MCP

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/harshbahiram/database-intelligence-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/harshbahiram/database-intelligence-mcp/actions/workflows/ci.yml)

Database Intelligence MCP bridges the gap between artificial intelligence and relational databases through the Model Context Protocol.
It enables MCP-compatible AI assistants to understand database structures, execute validated read-only SQL queries, identify performance issues, detect data quality problems, monitor database health and generate comprehensive database audit reports.
Instead of manually writing complex SQL queries or navigating multiple database administration tools, users can interact with their PostgreSQL databases using natural language.

**28 tools · 5 resources · 2 resource templates · 10 prompts**

## Contents

- [Quick start](#quick-start)
- [MCP client setup](#mcp-client-setup)
- [Features](#features)
- [Architecture](#architecture)
- [Screenshots](#screenshots)
- [Configuration](#configuration)
- [Security](#security)
- [Docker deployment](#docker-deployment)
- [Development](#development)
- [Project structure](#project-structure)
- [Contributing and support](#contributing-and-support)
- [License](#license)

## Quick start

### Prerequisites

- Python 3.12 or later
- Docker with Docker Compose (for the sample database)
- An MCP-compatible client

### 1. Install the server

```sh
git clone https://github.com/harshbahiram/database-intelligence-mcp.git
cd database-intelligence-mcp
python -m venv .venv
```

Activate the virtual environment:

**Windows PowerShell**

```powershell
.\.venv\Scripts\Activate.ps1
```

**macOS and Linux**

```sh
source .venv/bin/activate
```

Install the package in the active environment. This creates the `database-mcp` command used
to start the server over standard input/output.

```sh
python -m pip install .
```

### 2. Configure PostgreSQL

For the sample database, create a `.env` file in the repository root. Replace both password
placeholders with distinct values and keep the database and role names as shown.

```dotenv
APP_ENV=development

POSTGRES_DB=database_mcp_db
POSTGRES_USER=postgres
POSTGRES_PASSWORD=replace_with_admin_password
POSTGRES_PORT=5433

DB_HOST=127.0.0.1
DB_PORT=5433
DB_NAME=database_mcp_db
DB_USER=mcp_reader
DB_PASSWORD=replace_with_reader_password
```

Start the sample database:

```sh
docker compose up -d --wait postgres
```

The initialization scripts create the `mcp_reader` role and seed the sample tables when the database
volume is first created. Changing passwords in `.env` does not update credentials in an existing
volume. Git ignores the local `.env` file.

**Using an existing database?** Skip the Compose step. Set `DB_HOST`, `DB_PORT`, `DB_NAME`,
`DB_USER`, and `DB_PASSWORD` in your client configuration for a role with read access to the
schemas and tables you want to explore.

### 3. Verify the connection

Follow the [MCP client setup](#mcp-client-setup), then ask your assistant to run `test_connection`.
For the sample database, look for `status` = `connected`, `username` = `mcp_reader`, and
`read_only` = `on`. Try asking “How are orders related to customers in the public schema?”

## MCP client setup

The client runs the server using `python -m database_mcp.server` over `stdio`. Set `command` in the
client configuration to the absolute path of the Python executable in your virtual environment.

### Claude Desktop

Merge the example's `database-intelligence` entry into the `mcpServers` object in your local
`claude_desktop_config.json`. Set the Python path and the same reader password you used for
PostgreSQL, then fully quit and reopen Claude Desktop. The config stores the password in plain
text, so keep it private. [Claude Desktop example](examples/claude_desktop_config.json)

### VS Code

Use [examples/vscode_mcp_config.json](examples/vscode_mcp_config.json) as a template for
`.vscode/mcp.json`. Update the executable path. The configuration reads `MCP_DB_PASSWORD` from the
environment and passes it to the server as `DB_PASSWORD`.

**Windows PowerShell**

```powershell
$readerPassword = Read-Host "PostgreSQL reader password" -AsSecureString
$env:MCP_DB_PASSWORD = [System.Net.NetworkCredential]::new('', $readerPassword).Password
code .
```

In VS Code, run **MCP: List Servers** and start `database-intelligence`. Environment variables are
not encrypted credential storage.

### MCP Inspector

To explore tools, resources, and prompts interactively, start the Inspector from the repository
root with the virtual environment active and PostgreSQL running. The MCP CLI uses `uv` and
`npx` (from npm) for this command, so both must be on your path.

```sh
mcp dev --with-editable . src/database_mcp/server.py
```

## Features

| Area | Capabilities |
| --- | --- |
| Schema discovery | List schemas and tables, inspect columns and constraints, view relationships, and generate ER diagrams |
| Query analysis | Validate SQL, preview tables, execute read-only queries, and inspect estimated execution plans |
| Performance | Review indexes and usage, find missing foreign-key indexes, and generate advisory recommendations |
| Data quality | Detect duplicates, null values, and orphan records; profile columns; and score tables |
| Operations | Inspect database health, storage, connections, locks, and table maintenance |
| Reporting | Generate database audit and data-quality reports |

### MCP tools

The 28 tools are grouped by function:

| Group | Tools |
| --- | --- |
| Server and connectivity | `server_status`, `test_connection` |
| Schema | `list_schemas`, `list_tables`, `describe_table`, `get_relationships`, `get_table_statistics` |
| Queries | `preview_table`, `validate_query`, `execute_query` |
| Performance | `explain_query`, `analyze_indexes`, `get_index_usage_summary`, `detect_missing_foreign_key_indexes`, `recommend_indexes` |
| Data quality | `detect_duplicates`, `detect_null_values`, `detect_orphan_records`, `profile_column`, `score_table_quality`, `generate_data_quality_report` |
| Health and operations | `get_database_health`, `get_database_size`, `get_active_connections`, `analyze_table_maintenance`, `get_database_locks` |
| Visualization and audit | `generate_er_diagram`, `generate_audit_report` |

Both audit tools require an accessible schema. Missing schemas and schemas without USAGE return
the same error. In a comprehensive audit, `scope_status: empty` means the reader can access the
schema and sees no tables or views in the information schema. Schema sections with nothing to
assess report `not_evaluated`. A report mixing such sections with completed database health
checks reports `partial`. Standalone quality reports use `no_tables` for an accessible scope
with no eligible tables. Partial and failed table assessments retain their counts in the
comprehensive report.

### Resources and prompts

The server exposes five fixed-URI resources:

| URI | Purpose |
| --- | --- |
| `database://server/info` | Server information |
| `database://server/capabilities` | Available tools, resources, templates, and prompts |
| `database://server/security` | Security controls and limitations |
| `database://overview` | Database overview |
| `database://schemas` | Accessible schemas |

Resource templates provide schema and table details:

- `database://schemas/{schema}`
- `database://schemas/{schema}/tables/{table}`

Ten reusable prompts guide database exploration, table analysis, auditing, query optimization, index
review, execution-plan analysis, data-quality checks, health diagnostics, lock troubleshooting, and
maintenance review.

## Architecture

The MCP client launches the Python server as a subprocess and communicates over standard input/output
(`stdio`). The server validates SQL and routes database operations through a Psycopg connection pool.

```mermaid
flowchart LR
    Client[MCP client] <-->|stdio| Server[FastMCP server]
    Server --> Tools[Schema and analysis tools]
    Tools -->|User-supplied SQL| Validator[SQLGlot SQL validator]
    Tools --> Pool[Psycopg connection pool]
    Pool -->|Read-only transactions| DB[(PostgreSQL)]
```

Query results use column names as dictionary keys. Give each output column a unique name with
`AS` when joining tables with overlapping names. `execute_query` rejects duplicate labels,
including when the result is empty.

For `execute_query`, the request lifecycle is:

```mermaid
sequenceDiagram
    participant Client as MCP client
    participant Server as MCP server
    participant Validator as SQL validator
    participant DB as PostgreSQL

    Client->>Server: execute_query
    Server->>Validator: Validate the statement
    alt Validation fails
        Validator-->>Server: Reject the statement
        Server-->>Client: Return a tool error
    else Validation succeeds
        Validator-->>Server: Return the parsed statement
        Server->>DB: Execute in a read-only transaction
        DB-->>Server: Return bounded results
        Server-->>Client: Return rows and truncation status
    end
```

`execute_query` returns up to 100 rows by default, subject to `QUERY_MAX_ROWS`. It fetches one extra row
to determine whether the result was truncated. `explain_query` inspects an estimated plan without
executing the query.

## Screenshots

Example interactions with the MCP server:

### Connection status

![MCP client showing server status and a successful read-only PostgreSQL connection](docs/assets/screenshots/mcp1.png)

### Schema discovery

![MCP client listing tables, columns, keys, and relationships in the public schema](docs/assets/screenshots/mcp2.png)

### Read-only query

![MCP client generating and executing a read-only query and displaying its results](docs/assets/screenshots/mcp3.png)

### ER diagram

![Entity-relationship diagram generated from the sample database schema](docs/assets/screenshots/mcp4.png)

## Configuration

The server reads `.env` from its working directory. Environment variables take precedence.
Desktop clients can launch from another directory, so the client examples pass connection settings
directly to the server.

| Variable | Default | Description |
| --- | --- | --- |
| `APP_ENV` | `development` | Environment mode: `development`, `testing`, or `production` |
| `DB_HOST` | `127.0.0.1` | PostgreSQL host |
| `DB_PORT` | `5433` | PostgreSQL port |
| `DB_NAME` | Required | Database name |
| `DB_USER` | Required | Database role |
| `DB_PASSWORD` | Required | Database password |
| `DB_SSLMODE` | `prefer` | PostgreSQL SSL mode |
| `DB_SSLROOTCERT` | Unset | Trusted CA certificate path; required in production |
| `DB_POOL_MIN_SIZE` | `1` | Minimum pooled connections |
| `DB_POOL_MAX_SIZE` | `5` | Maximum pooled connections |
| `DB_CONNECT_TIMEOUT` | `5` | Connection timeout in seconds |
| `DB_STATEMENT_TIMEOUT` | `10000` | Statement timeout in milliseconds |
| `DB_LOCK_TIMEOUT` | `3000` | Lock wait timeout in milliseconds |
| `DB_IDLE_TRANSACTION_TIMEOUT` | `30000` | Idle transaction timeout in milliseconds |
| `QUERY_DEFAULT_LIMIT` | `100` | Default query result row limit |
| `QUERY_MAX_ROWS` | `1000` | Maximum query result rows |
| `QUERY_MAX_LENGTH` | `10000` | Maximum SQL statement length |
| `FIELD_MAX_BYTES` | `65536` | Maximum serialized field size in bytes |
| `RESPONSE_MAX_BYTES` | `1048576` | Maximum response payload in bytes |
| `MAX_IN_FLIGHT` | `5` | Concurrent database-backed requests per stdio session |
| `REQUEST_TIMEOUT_SECONDS` | `30` | End-to-end deadline for a database-backed request |
| `REQUESTS_PER_MINUTE` | `120` | Sliding-window limit for database-backed requests |

Production requires `DB_SSLMODE=verify-full` and a readable, nonempty CA file. Grant
schema USAGE and SELECT directly to a dedicated login. Each new pooled connection checks
the effective role, memberships, ownership and write privileges. This policy rejects group
membership, including NOINHERIT roles. Check schema CREATE and database CREATE and
TEMPORARY privileges inherited from PUBLIC. Changing PUBLIC privileges affects other
roles, so review existing grants with the database administrator first.

For Compose, add the following service override and include it with `-f` when launching
the server. Set `DB_HOST` to the hostname on the certificate.

```yaml
services:
  mcp:
    volumes:
      - ./certs/root.crt:/run/certs/root.crt:ro
    environment:
      APP_ENV: production
      DB_SSLMODE: verify-full
      DB_SSLROOTCERT: /run/certs/root.crt
      DB_HOST: postgres.example.internal
```

Oversized results return a byte-budget error. Reduce the selected columns, returned values
or row limit and retry. Partitioned parents expose their own catalog statistics and sizes.
Inspect individual partitions for physical storage and row estimates. User queries can use
ordinary unqualified application table names. Qualify application tables whose names start
with `pg_`. Catalog and user-defined type casts are restricted. The `explain_query`
tool uses PL/pgSQL to check the plan size on PostgreSQL before transfer.

## Security

The server uses SQL validation, read-only transactions, bounded query results, timeouts, and
connection-pool limits as defense-in-depth controls. PostgreSQL permissions remain the final
authorization boundary. Use a dedicated least-privilege role; never connect as a superuser or database
owner.

Additional considerations:

- SQL validation does not replace database permissions or review of trusted database functions.
- Row limits do not bound database computation or response size.
- Index recommendations are advisory and are not applied automatically.
- Query results may be processed by the connected AI provider.
- Production deployments require appropriate TLS, network controls, and database monitoring.

Read the `database://server/security` MCP resource for the server's access controls and
limitations. Report suspected vulnerabilities privately to the maintainer.

## Docker deployment

With the sample database running, build the MCP image from the repository root.

```sh
docker compose -f docker-compose.yml -f compose.mcp.yml build mcp
```

Configure your MCP client to launch the following command from the repository root. For a client
with separate `command` and `args` fields, use `docker` as the command and each subsequent word
as a separate argument. If the client starts elsewhere, use absolute paths for both Compose files.

```sh
docker compose -f docker-compose.yml -f compose.mcp.yml run --rm --no-deps -T mcp
```

The MCP container connects to PostgreSQL on the Compose network at
`database-mcp-postgres:5432`. A native Python process uses the published host port, `127.0.0.1:5433`.
The container uses a non-root user, a read-only filesystem, dropped capabilities, and
`no-new-privileges`. Review the configuration for your deployment environment before exposing it
beyond a trusted network.

## Development

Install the locked development environment with `uv sync --locked --extra dev` and activate it. With a local Docker
engine running, use the same disposable PostgreSQL entry point as CI. It creates a unique Compose
project, volume, credentials and loopback port, verifies the database identity and per-run marker,
and removes the project's resources on exit. The test suite ignores application dotenv settings.

```powershell
python scripts/run_tests.py --cov=database_mcp --cov-report=term-missing --cov-fail-under=98
```

Pass pytest paths or selectors to the same command for targeted integration tests. Pure unit tests
can run directly with `python -m pytest -m "not integration"`.

Run `python scripts/run_tests.py --smoke` to build a wheel, install it into a fresh environment,
exercise production TLS and launch the container over stdio. Docker and uv are required.

CI tests Python 3.12 and 3.13 with PostgreSQL 16 and enforces a 98% coverage threshold. See the
[CI workflow](.github/workflows/ci.yml) and [review findings and verification](docs/remediation.md).

To build and validate the Python package:

```sh
python -m pip install build twine
python -m build
python -m twine check dist/*
```

## Project structure

```text
database-intelligence-mcp/
├── .github/workflows/ci.yml
├── docs/assets/screenshots/
├── examples/
├── scripts/database/
├── src/database_mcp/
│   ├── analyzers/
│   ├── database/
│   ├── prompts/
│   ├── resources/
│   ├── security/
│   ├── tools/
│   └── visualization/
├── tests/
├── compose.mcp.yml
├── docker-compose.yml
├── Dockerfile
└── pyproject.toml
```

## Contributing and support

Contributions, bug reports, and feature suggestions are welcome.

1. Fork the repository and create a focused feature branch.
2. Add or update tests for behavior changes.
3. Run Ruff and the test suite.
4. Open a pull request with a concise description of the change.

Report bugs and setup issues in the [GitHub issue tracker](https://github.com/harshbahiram/database-intelligence-mcp/issues).
Do not include credentials, private queries, or confidential records in issues or pull requests.

## License

This project is distributed under the [MIT License](LICENSE).

## Maintainer

**Harsh Rajendra Bahiram** · [GitHub](https://github.com/harshbahiram)
