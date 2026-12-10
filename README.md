# Database Intelligence MCP

[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/downloads/)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-336791.svg)](https://www.postgresql.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/harshbahiram/database-intelligence-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/harshbahiram/database-intelligence-mcp/actions/workflows/ci.yml)

A read-only PostgreSQL intelligence server for MCP-compatible AI assistants.

Database Intelligence MCP connects tools such as Claude Desktop and VS Code to PostgreSQL through the
Model Context Protocol (MCP). It gives an assistant controlled access to schema metadata, query execution,
execution plans, performance diagnostics, data-quality checks, storage statistics, and database health reports.

**28 tools · 5 fixed-URI resources · 2 resource templates · 10 prompts**

## Contents

- [Capabilities](#capabilities)
- [How It Works](#how-it-works)
- [Quick Start](#quick-start)
- [MCP Client Configuration](#mcp-client-configuration)
- [Sample Database](#sample-database)
- [Deployment](#deployment)
- [Configuration](#configuration)
- [Development](#development)
- [Documentation](#documentation)
- [Security](#security)
- [Contributing and Support](#contributing-and-support)
- [License](#license)

## Capabilities

| Area | Available operations |
| --- | --- |
| Schema discovery | List tables and schemas, inspect columns and constraints, view relationships, and generate Mermaid ER diagrams |
| Query analysis | Validate SQL, execute read-only statements, estimate execution plans, and analyze query structure |
| Performance | Review index usage, recommend candidate indexes, find missing foreign-key indexes, and inspect maintenance statistics |
| Data quality | Detect duplicates, null values, orphan records, and missing foreign-key indexes; profile columns and score tables |
| Database operations | Inspect connections, locks, storage, table sizes, health, and active sessions |
| Reporting | Generate audit and data-quality reports |

The server exposes:

- 28 tools for database operations and analysis
- 5 fixed-URI resources plus 2 resource templates for metadata discovery
- 10 prompts for guided database, performance, quality, and troubleshooting workflows

Use `database://server/capabilities` to retrieve the live capability inventory from a connected server.

## How It Works

```mermaid
flowchart LR
    Client[MCP client] -->|stdio| Server[FastMCP server]
    Server --> Validator[SQLGlot SQL validator]
    Server --> Tools[Schema and analysis tools]
    Validator -->|Validated query| Pool[Psycopg connection pool]
    Tools --> Pool
    Pool -->|Read-only transaction| DB[(PostgreSQL)]
```

The MCP client starts the Python server as a subprocess and communicates over standard I/O. The server
validates SQL, uses bounded result fetching, and executes database operations through a configured
connection pool. PostgreSQL permissions remain the final authorization boundary.

### Query lifecycle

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
        Server-->>Client: Return an MCP tool error
    else Validation succeeds
        Validator-->>Server: Return the parsed statement
        Server->>DB: Start a read-only transaction
        Server->>DB: Execute SQL and fetch limit + 1 rows
        DB-->>Server: Return available rows
        Server-->>Client: Return columns, bounded rows, and truncation status
    end
```

`execute_query` defaults to 100 rows and may fetch at most the configured `QUERY_MAX_ROWS` limit.
Fetching one extra row allows the server to indicate whether additional results remain. Use
`explain_query` to inspect an estimated PostgreSQL execution plan before executing a statement.

> [!IMPORTANT]
> SQL validation and read-only transactions are defense-in-depth controls, not substitutes for least-privilege
> PostgreSQL roles. Never connect with a superuser, database owner, or unrestricted administrative account.

## Quick Start

### Prerequisites

- Python 3.12 or 3.13
- Docker with Docker Compose
- An MCP-compatible client
- PostgreSQL client tools are optional

### 1. Clone and create a virtual environment

```sh
git clone https://github.com/harshbahiram/database-intelligence-mcp.git
cd database-intelligence-mcp

python -m venv .venv
```

Activate the environment:

**Windows PowerShell**

```powershell
.\.venv\Scripts\Activate.ps1
```

**macOS and Linux**

```sh
source .venv/bin/activate
```

Install the project in editable mode:

```sh
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

### 2. Configure and start PostgreSQL

Create a `.env` file in the repository root. Use separate passwords for the PostgreSQL administrator and
the restricted `mcp_reader` role.

```dotenv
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

On the first start, PostgreSQL initializes the `mcp_reader` role and the sample tables. The default data
volume preserves database state across later starts.

Changing `POSTGRES_PASSWORD` or `DB_PASSWORD` in `.env` does not rotate credentials already stored in an
existing PostgreSQL volume. Remove the volume only when you intentionally want to reset the local database:

```sh
docker compose down -v
docker compose up -d --wait postgres
```

The database initialization files are in [scripts/database/](scripts/database/).

### 3. Verify the server

With the sample database running, call `test_connection` from your MCP client. A successful result contains:

```json
{
  "status": "connected",
  "database": "database_mcp_db",
  "username": "mcp_reader",
  "read_only": "on"
}
```

## MCP Client Configuration

The client launches `database-mcp` or `python -m database_mcp.server` over stdio. Replace placeholder paths
and credentials with values from your environment.

### Claude Desktop

Use [examples/claude_desktop_config.json](examples/claude_desktop_config.json) as a starting point.
On Windows, set `command` to the absolute path of `.venv\Scripts\python.exe`.

```json
{
  "mcpServers": {
    "database-intelligence": {
      "command": "C:\\path\\to\\database-intelligence-mcp\\.venv\\Scripts\\python.exe",
      "args": ["-m", "database_mcp.server"],
      "env": {
        "DB_HOST": "127.0.0.1",
        "DB_PORT": "5433",
        "DB_NAME": "database_mcp_db",
        "DB_USER": "mcp_reader",
        "DB_PASSWORD": "replace_with_reader_password",
        "DB_SSLMODE": "prefer"
      }
    }
  }
}
```

Restart Claude Desktop after updating its MCP configuration.

### VS Code

Use [examples/vscode_mcp_config.json](examples/vscode_mcp_config.json). The example reads
`MCP_DB_PASSWORD` from the editor environment and maps it to `DB_PASSWORD`.

**Windows PowerShell**

```powershell
$readerPassword = Read-Host "PostgreSQL reader password" -AsSecureString
$env:MCP_DB_PASSWORD = [System.Net.NetworkCredential]::new('', $readerPassword).Password
code .
```

**macOS and Linux**

```sh
read -rsp "PostgreSQL reader password: " MCP_DB_PASSWORD
echo
export MCP_DB_PASSWORD
code .
```

Run **MCP: List Servers** in VS Code and start `database-intelligence`.

## Sample Database

The Compose setup seeds an e-commerce database with customers, products, orders, and order items.

```mermaid
erDiagram
    customers ||--o{ orders : places
    orders ||--o{ order_items : contains
    products ||--o{ order_items : "appears in"

    customers {
        integer id PK
        varchar name
        varchar email
        varchar city
        timestamptz created_at
    }
    products {
        integer id PK
        varchar name
        varchar category
        numeric price
        integer stock
    }
    orders {
        integer id PK
        integer customer_id FK
        timestamptz order_date
        varchar status
    }
    order_items {
        integer id PK
        integer order_id FK
        integer product_id FK
        integer quantity
        numeric unit_price
    }
```

Try these examples in your MCP client:

- "Which customer email addresses appear more than once?"
- "How many orders has each customer placed, including customers with zero orders?"
- "Show the relationships connected to `public.orders`."
- "Explain a query that joins customers and orders."
- "Audit data quality in the `public` schema."

The duplicate check can also be called directly:

```json
{
  "table": "customers",
  "columns": ["email"]
}
```

The seed intentionally includes duplicate customers and repeated email addresses for data-quality examples.

## Deployment

### Existing PostgreSQL database

Skip the local database setup and configure the MCP client with a dedicated reader role:

```dotenv
DB_HOST=db.example.com
DB_PORT=5432
DB_NAME=application_db
DB_USER=mcp_reader
DB_PASSWORD=your-secret
DB_SSLMODE=require
```

For `APP_ENV=production`, the server requires:

- `DB_SSLMODE=verify-full`
- `DB_SSLROOTCERT` pointing to a trusted CA certificate
- A database role other than `postgres`
- A non-empty database password

See [Production Configuration](docs/production-configuration.md) for the complete example and security
requirements.

### Docker Compose

After starting the sample PostgreSQL database, build the MCP image:

```sh
docker compose -f docker-compose.yml -f compose.mcp.yml build mcp
```

The MCP container connects to PostgreSQL through the Compose network at
`database-mcp-postgres:5432`, while a native Python process connects through the published host port
`127.0.0.1:5433`.

The container configuration is a hardened local-development path. Run a deployment-specific security review
before exposing it outside a trusted environment.

## Configuration

| Variable | Default | Description |
| --- | ---: | --- |
| `APP_ENV` | `development` | Environment mode: `development`, `testing`, or `production` |
| `DB_HOST` | `127.0.0.1` | PostgreSQL host |
| `DB_PORT` | `5433` | PostgreSQL port |
| `DB_NAME` | required | Database name |
| `DB_USER` | required | Dedicated database role |
| `DB_PASSWORD` | required | Database password stored in an environment variable or secret |
| `DB_SSLMODE` | `prefer` | SSL mode |
| `DB_SSLROOTCERT` | unset | CA certificate path required for production |
| `DB_POOL_MIN_SIZE` | `1` | Minimum pooled connections |
| `DB_POOL_MAX_SIZE` | `5` | Maximum pooled connections |
| `DB_CONNECT_TIMEOUT` | `5` | Connection timeout in seconds |
| `DB_STATEMENT_TIMEOUT` | `10000` | Statement timeout in milliseconds |
| `DB_LOCK_TIMEOUT` | `3000` | Lock wait timeout in milliseconds |
| `DB_IDLE_TRANSACTION_TIMEOUT` | `30000` | Idle transaction timeout in milliseconds |
| `QUERY_DEFAULT_LIMIT` | `100` | Default row limit |
| `QUERY_MAX_ROWS` | `1000` | Maximum allowed row result |
| `QUERY_MAX_LENGTH` | `10000` | Maximum SQL statement length |

The settings implementation validates default limits, pool limits, database credentials, and timeout
consistency at startup.

## MCP Resources and Prompts

Fixed-URI resources include:

| URI | Purpose |
| --- | --- |
| `database://server/info` | Server information |
| `database://server/capabilities` | Live tool, resource, template, and prompt inventory |
| `database://server/security` | Security controls and limitations |
| `database://overview` | Database-wide overview |
| `database://schemas` | Accessible schema discovery |

Resource templates:

| URI template | Purpose |
| --- | --- |
| `database://schemas/{schema}` | Schema metadata |
| `database://schemas/{schema}/tables/{table}` | Table metadata |

Guided prompts cover database exploration, table analysis, database auditing, query optimization, index
review, execution-plan analysis, data-quality auditing, health diagnostics, lock contention, and maintenance.

Full examples are documented in [MCP Resources and Prompts](docs/mcp-resources-and-prompts.md).

## Development

Install development dependencies and run the same checks used by CI:

```sh
python -m pip install -e ".[dev]"
ruff check .
ruff format --check .
python -m pytest --cov=database_mcp --cov-report=term-missing --cov-fail-under=98
```

CI tests Python 3.12 and 3.13, starts PostgreSQL 16, and enforces the repository's 98% coverage threshold.
See [.github/workflows/ci.yml](.github/workflows/ci.yml).

Before submitting a change:

1. Start the PostgreSQL test environment.
2. Add focused tests for changed behavior.
3. Run lint, formatting, and the complete test suite.
4. Do not include credentials, private queries, or sample production data.

## Documentation

- [Claude Desktop integration](docs/claude-desktop-integration.md)
- [Production configuration](docs/production-configuration.md)
- [MCP resources and prompts](docs/mcp-resources-and-prompts.md)
- [Performance intelligence](docs/performance-intelligence.md)
- [Data-quality intelligence](docs/data-quality-intelligence.md)
- [Operational intelligence](docs/operational-intelligence.md)
- [Testing and security](docs/testing-and-security.md)
- [Package distribution](docs/package-distribution.md)
- [Security policy](SECURITY.md)

## Security

The server is designed around:

- Dedicated, least-privilege PostgreSQL roles
- SQL validation with SQLGlot
- Read-only database transactions
- Statement, lock, and idle-transaction timeouts
- Query length and result limits
- A connection-pool boundary
- Environment-based credential configuration
- Security and adversarial-SQL regression tests

Review [SECURITY.md](SECURITY.md) before production use. Database administrators remain responsible for
object permissions, row-level security, network controls, and trusted database functions.

## Contributing and Support

The project author is Harsh Rajendra Bahiram.

- Report bugs or setup problems in the [issue tracker](https://github.com/harshbahiram/database-intelligence-mcp/issues)
- Submit a pull request for a focused change
- Include affected tool names and reproducible steps in bug reports
- Remove credentials and confidential query results before posting

## License

Database Intelligence MCP is released under the [MIT License](LICENSE).
