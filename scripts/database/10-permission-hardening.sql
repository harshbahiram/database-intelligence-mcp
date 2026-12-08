BEGIN;

ALTER ROLE mcp_reader WITH
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS
    NOINHERIT;

ALTER ROLE mcp_reader
    SET default_transaction_read_only = on;

ALTER ROLE mcp_reader
    SET statement_timeout = '10s';

ALTER ROLE mcp_reader
    SET lock_timeout = '3s';

ALTER ROLE mcp_reader
    SET idle_in_transaction_session_timeout = '30s';

ALTER ROLE mcp_reader
    SET search_path = pg_catalog, public;

REVOKE CREATE, TEMPORARY
ON DATABASE database_mcp_db
FROM PUBLIC;

REVOKE CREATE, TEMPORARY
ON DATABASE database_mcp_db
FROM mcp_reader;

GRANT CONNECT
ON DATABASE database_mcp_db
TO mcp_reader;

REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM mcp_reader;

REVOKE INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER
ON ALL TABLES IN SCHEMA public
FROM mcp_reader;

REVOKE ALL PRIVILEGES
ON ALL SEQUENCES IN SCHEMA public
FROM mcp_reader;

COMMIT;