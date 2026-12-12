\getenv marker MCP_TEST_MARKER
COMMENT ON DATABASE :"DBNAME" IS :'marker';

CREATE SCHEMA audit_empty;
GRANT USAGE ON SCHEMA audit_empty TO mcp_reader;
CREATE SCHEMA audit_private;

CREATE SCHEMA pgsales;
GRANT USAGE ON SCHEMA pgsales TO mcp_reader;
CREATE TABLE pgsales.events(id integer, body text) PARTITION BY RANGE (id);
CREATE TABLE pgsales.events_2026 PARTITION OF pgsales.events FOR VALUES FROM (0) TO (100);
GRANT SELECT ON ALL TABLES IN SCHEMA pgsales TO mcp_reader;
ALTER TABLE pgsales.events_2026 ALTER COLUMN body SET STORAGE EXTERNAL;
INSERT INTO pgsales.events VALUES (1, repeat('x', 2000000));

-- Dedicated negative controls exist only in this randomly named disposable database.
\getenv reader_password DB_PASSWORD
CREATE ROLE fixture_writer LOGIN PASSWORD :'reader_password';
GRANT UPDATE(body) ON pgsales.events TO fixture_writer;
CREATE ROLE fixture_member LOGIN NOINHERIT PASSWORD :'reader_password';
GRANT fixture_writer TO fixture_member;
