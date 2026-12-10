\getenv marker MCP_TEST_MARKER
COMMENT ON DATABASE :"DBNAME" IS :'marker';

CREATE SCHEMA audit_empty;
GRANT USAGE ON SCHEMA audit_empty TO mcp_reader;
CREATE SCHEMA audit_private;
