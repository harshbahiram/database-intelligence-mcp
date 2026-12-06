BEGIN;

CREATE SCHEMA IF NOT EXISTS security_test;

CREATE TABLE IF NOT EXISTS security_test.accounts (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL,
    password_hash TEXT NOT NULL,
    api_key TEXT NOT NULL
);

INSERT INTO security_test.accounts (
    username,
    email,
    password_hash,
    api_key
)
SELECT
    'demo_user',
    'demo@example.com',
    'synthetic_password_hash',
    'synthetic_api_key'
WHERE NOT EXISTS (
    SELECT 1 FROM security_test.accounts
);

REVOKE ALL ON SCHEMA security_test FROM PUBLIC;

REVOKE ALL ON security_test.accounts
FROM PUBLIC, mcp_reader;

GRANT USAGE ON SCHEMA security_test TO mcp_reader;

GRANT SELECT (id, username)
ON security_test.accounts TO mcp_reader;

COMMIT;