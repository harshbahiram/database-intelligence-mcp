# Database Intelligence MCP

**Read-only PostgreSQL analysis for AI assistants**

Database Intelligence MCP connects clients such as Claude Desktop and VS Code to PostgreSQL through the Model Context Protocol (MCP). Ask how two tables relate, why a query might be slow, or which customer records share an email address. The server supplies the schema metadata, query results, and estimated plans that the assistant uses to answer.

**28 tools · 5 resources · 2 resource templates · 10 prompts**

[Quick start](#quick-start) · [System architecture](#architecture-and-database-access) · [Query lifecycle](#query-lifecycle) · [Sample schema](#sample-database-schema) · [Deployment paths](#deployment-paths)

## What you can do

| Task | What the server provides |
| --- | --- |
| Explore a schema | List accessible tables, inspect columns and foreign keys, and generate a Mermaid entity-relationship diagram. |
| Query data | Preview rows, validate SQL, and execute read-only queries with configurable result limits. |
| Investigate performance | Inspect estimated query plans, review index usage, and find foreign keys that lack a supporting index. Index recommendations are advisory. |
| Check data quality | Find duplicate values, missing data, and orphaned references. Profile a column or generate a table quality report. |
| Review database health | Inspect storage, connections, locks, and table maintenance statistics. Generate an audit report and opt in to data quality scans when needed. |

## Screenshots

These examples follow the sample e-commerce database from the first connection check to a diagram of its tables. Select an image to view it at full size.

| Verify the connection | Explore the schema |
| --- | --- |
| [![Connection check showing the database name, reader role, PostgreSQL version, and read-only status](docs/assets/screenshots/mcp1.png)](docs/assets/screenshots/mcp1.png) | [![Schema inspection showing the columns, types, and defaults for public.customers](docs/assets/screenshots/mcp2.png)](docs/assets/screenshots/mcp2.png) |
| **Count orders per customer** | **Visualize table relationships** |
| [![Validated SELECT query that joins customers to orders and counts orders per customer](docs/assets/screenshots/mcp3.png)](docs/assets/screenshots/mcp3.png) | [![Entity-relationship diagram showing the foreign key from orders to customers](docs/assets/screenshots/mcp4.png)](docs/assets/screenshots/mcp4.png) |

## Quick start

The following setup runs the MCP server in a local Python environment and starts the sample PostgreSQL 16 database with Docker Compose. You need Python 3.12 or later, Docker with Compose, and an MCP client that supports stdio.

### 1. Install the server

```sh
git clone https://github.com/harshbahiram/database-intelligence-mcp.git
cd database-intelligence-mcp
python -m venv .venv
```

Activate the environment with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on macOS and Linux. Then install the package from the repository root.

```sh
python -m pip install -e .
```

### 2. Start the sample database

Create a `.env` file in the repository root with the settings below. Replace each password placeholder with a different local password. Keep the database name and reader role as shown because the initialization scripts use those names.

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

```sh
docker compose up -d --wait postgres
```

On the first start with an empty volume, PostgreSQL creates the reader role and seeds `customers`, `products`, `orders`, and `order_items`. Later starts reuse the volume. Changing a password in `.env` alone does not rotate the stored PostgreSQL password. [Database initialization scripts](scripts/database/)

### 3. Connect an MCP client

The client launches the server as a subprocess. Both examples below use the virtual environment's Python executable with the arguments `-m database_mcp.server`. Replace the Windows example path with the absolute interpreter path on your machine. On macOS and Linux, use the Python executable under `.venv/bin/`.

| Client | Setup |
| --- | --- |
| Claude Desktop | Add the `database-intelligence` entry under `mcpServers` in your local `claude_desktop_config.json`. Set `DB_PASSWORD` to the reader password from `.env` and restart the client. [Claude Desktop configuration](examples/claude_desktop_config.json) |
| VS Code | Add the `database-intelligence` entry under `servers` in `.vscode/mcp.json`. The example reads `MCP_DB_PASSWORD` from the editor's environment and passes it to the server as `DB_PASSWORD`. [VS Code configuration](examples/vscode_mcp_config.json) |

For VS Code, fully quit the editor, then run the commands for your shell from the repository root. At the prompt, enter the same reader password you set as `DB_PASSWORD` in `.env`.

**PowerShell**

```powershell
$readerPassword = Read-Host "PostgreSQL reader password" -AsSecureString
$env:MCP_DB_PASSWORD = [System.Net.NetworkCredential]::new('', $readerPassword).Password
code .
```

**Bash**

```bash
read -rsp "PostgreSQL reader password: " MCP_DB_PASSWORD
echo
export MCP_DB_PASSWORD
code .
```

In VS Code, run **MCP: List Servers** and start `database-intelligence`.

Call `test_connection` from the client. With the sample configuration, the result should include `"status": "connected"`, `"username": "mcp_reader"`, and `"read_only": "on"`.

### 4. Try it with the sample data

> Which email addresses appear more than once in `public.customers`?

To run the same check directly, call `detect_duplicates` with these arguments.

```json
{
  "table": "customers",
  "columns": ["email"]
}
```

In a freshly seeded database, the email `amit@example.com` appears twice. For the order-count example in the screenshots, ask "How many orders has each customer placed? Include customers with zero orders." Grouping by customer ID keeps two customers with the same name distinct. [Sample data](scripts/database/02-seed.sql)

### Sample database schema

Each order belongs to one customer. Each line item records the product, quantity, and unit price for that order. The diagram shows the keys and columns used in the examples.

```mermaid
erDiagram
    customers ||..o{ orders : places
    orders ||..o{ order_items : contains
    products ||..o{ order_items : "appears in"
    customers {
        integer id PK
        varchar name
        varchar email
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
    products {
        integer id PK
        varchar name
        numeric price
    }
```

## Architecture and database access

```mermaid
flowchart LR
    Client[MCP client] -->|stdio| Server[FastMCP server]
    Server -->|User SQL| Validator[SQLGlot validation]
    Validator -->|validate_query| Result[Return validation result]
    Validator -->|execute_query or explain_query, valid SQL| Pool[Psycopg connection pool]
    Server --> Tools[Schema and analysis tools]
    Tools --> Pool
    Pool -->|Read-only transactions| DB[(PostgreSQL)]
```

The client launches the Python server over standard input and output. `validate_query` checks SQL locally and returns its result to the client. After validation, `execute_query` sends the query to PostgreSQL and `explain_query` requests an estimated plan. The connection pool configures read-only transactions and statement and lock timeouts. The database role determines which records the assistant can read. [SQL validator](src/database_mcp/security/sql_validator.py) · [Connection settings](src/database_mcp/database/connection.py)

### Query lifecycle

```mermaid
sequenceDiagram
    participant Client as MCP client
    participant Server as MCP server
    participant Validator as SQL validator
    participant DB as PostgreSQL
    Client->>Server: Call execute_query with SQL
    Server->>Validator: Validate the statement
    alt SQL fails validation
        Validator-->>Server: Reject the statement
        Server-->>Client: Return a tool error
    else SQL passes validation
        Validator-->>Server: Return parsed statement
        Server->>DB: Start a read-only transaction
        Server->>DB: Execute SQL and fetch up to limit + 1 rows
        DB-->>Server: Return available rows
        Server-->>Client: Return columns, bounded rows, and truncation flag
    end
```

`execute_query` returns up to 100 rows by default. Fetching one extra row lets it report whether more results exist. Even a short result can require a large scan. To inspect an estimated plan before running a query, use `explain_query`. [Query implementation](src/database_mcp/database/query.py)

## MCP tools, resources, and prompts

Tools perform actions such as validating a query or generating a report. Resources expose database context by URI. Prompts guide the assistant through multi-step tasks. Read `database://server/capabilities` in your client for the full inventory registered by the running server.

| Workflow | Example tools | Reusable prompt |
| --- | --- | --- |
| Map a schema | `describe_table`, `get_relationships`, `generate_er_diagram` | `explore_database` |
| Investigate a query | `validate_query`, `explain_query`, `recommend_indexes` | `optimize_query` |
| Assess data quality | `detect_duplicates`, `profile_column`, `generate_data_quality_report` | `audit_data_quality` |
| Diagnose lock contention | `get_database_locks`, `get_active_connections` | `diagnose_lock_contention` |
| Audit a database | `get_database_health`, `generate_audit_report` | `audit_database` |

Start with `database://overview` for database-wide context. Use `database://schemas/public` for the sample schema or `database://schemas/public/tables/orders` to inspect one table.

## Other ways to run the server

### Deployment paths

Both local setups use stdio between the client and the server. The database address depends on where the server runs.

```mermaid
flowchart TD
    Client["MCP client"]
    Client -->|stdio| Native["Python server in local virtual environment"]
    Client -->|stdio| Container["MCP server in Compose container"]
    Native -->|"127.0.0.1:5433 (published port)"| DB[("Sample PostgreSQL database")]
    Container -->|"database-mcp-postgres:5432 (Compose network)"| DB
```

**With an existing PostgreSQL database.** Skip the sample database setup and set `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD` in the client configuration. Use a dedicated reader with access to the schemas and tables you want to expose. For `APP_ENV=production`, configure `DB_SSLMODE=verify-full` and set `DB_SSLROOTCERT` to the path of the trusted CA certificate. [Server settings](src/database_mcp/config.py)

**With Docker.** After starting the sample database, build the MCP image once from the repository root.

```sh
docker compose -f docker-compose.yml -f compose.mcp.yml build mcp
```

To launch the container from Claude Desktop, use this entry under `mcpServers`. Replace `C:/path/to/database-intelligence-mcp` in all three arguments with the absolute path to your clone. Compose can then find the reader credentials and both configuration files from any working directory.

```json
{
  "mcpServers": {
    "database-intelligence": {
      "command": "docker",
      "args": [
        "compose",
        "--env-file", "C:/path/to/database-intelligence-mcp/.env",
        "-f", "C:/path/to/database-intelligence-mcp/docker-compose.yml",
        "-f", "C:/path/to/database-intelligence-mcp/compose.mcp.yml",
        "run", "--rm", "--no-deps", "-T", "mcp"
      ]
    }
  }
}
```

## Development and support

Install the development dependencies in the active virtual environment. With the sample database running and the repository's `.env` configured, run the same lint, format, and coverage checks used in CI.

```sh
python -m pip install -e ".[dev]"
ruff check .
ruff format --check .
python -m pytest --cov=database_mcp --cov-report=term-missing --cov-fail-under=98
```

The CI workflow runs these checks on Python 3.12 and 3.13 and enforces a 98% coverage threshold. [CI configuration](.github/workflows/ci.yml)

Harsh Rajendra Bahiram is the project author. Open an issue for setup questions or bug reports, or submit a pull request with tests covering any behavior change. Include the affected tool and steps to reproduce a bug, and remove credentials and private query results before posting. [Issue tracker](https://github.com/harshbahiram/database-intelligence-mcp/issues)

## License

This project uses the [MIT License](LICENSE).
