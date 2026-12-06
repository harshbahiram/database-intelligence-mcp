\getenv reader_password DB_PASSWORD

CREATE ROLE mcp_reader
    WITH LOGIN
    PASSWORD :'reader_password';

ALTER ROLE mcp_reader
    SET default_transaction_read_only = on;

ALTER ROLE mcp_reader
    SET statement_timeout = '10s';

REVOKE CREATE ON SCHEMA public FROM PUBLIC;

GRANT CONNECT ON DATABASE database_mcp_db TO mcp_reader;
GRANT USAGE ON SCHEMA public TO mcp_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO mcp_reader;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT ON TABLES TO mcp_reader;